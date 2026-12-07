# local-ocr

PaddleOCR을 감싼 로컬 OCR 공통 모듈과, 결과를 확인하는 웹 화면입니다.
- 추론은 모두 로컬에서 합니다. 외부 API를 쓰지 않습니다.
- 모델은 첫 실행 때만 내려받아 `~/.paddlex`에 둡니다.

## 구조
```
local_ocr/                 재사용 모듈 (다른 프로젝트에 pip로 설치되는 부분)
  __init__.py              공개 API 모음: recognize, to_text, raw_text, format_log, OcrConfig, OcrText, OcrImageError, get_engine
  engine.py                PaddleOCR 설정·설정별 엔진 캐시·잠금, recognize, 입력 형식 변환
  text.py                  raw_text(반환 순서대로 한 줄씩), to_text(좌표로 줄·문단 정리)
  log.py                   format_log (print 로그 형식)
  cli.py, __main__.py      명령줄
app/                       웹 화면 + API (FastAPI 계층 구조, 이 폴더에서 실행)
  main.py                  앱 생성, 라우터 등록, / 에서 화면 제공
  core/config.py           설정 (HOST, PORT, MAX_UPLOAD_MB 환경 변수, 고를 수 있는 모델)
  api/router.py            /api 접두사
  api/routes/ocr.py        POST /api/ocr, GET /api/models, GET /api/health
  schemas/ocr.py           응답 모델 (Pydantic)
  services/ocr_service.py  입력 검사 → 인식 → 로그·텍스트 만들기
  static/index.html        화면
tests/                     pytest (샘플 이미지는 테스트가 직접 그림)
Dockerfile
run.sh                     개발용 실행 (--reload)
```
- `app/` 아래에는 `__init__.py`를 두지 않습니다 (네임스페이스 패키지). `local_ocr/`는 공개 API를 모으려고 `__init__.py`가 있습니다.
- pip로 설치되는 건 `local_ocr`뿐입니다. 웹(`app/`)은 이 프로젝트 폴더에서 실행합니다.

## 설치 (로컬)
```bash
~/.pyenv/versions/3.11.9/bin/python -m venv .venv
.venv/bin/pip install -e ".[web,dev]"
```
- Python 3.11 이상
- Mac arm64는 paddlepaddle 3.2.2까지만 있어 3.2.2로 고정
- 다른 프로젝트에서 모듈만 쓸 때: 그 프로젝트 가상환경에서 `pip install -e /경로/ocr`

## 모듈 사용
```python
from local_ocr import OcrConfig, format_log, raw_text, recognize, to_text

texts = recognize("chart.png")                  # 바이트, 경로, PIL 이미지, numpy 배열(RGB/RGBA/흑백) 가능
texts = recognize(data, min_score=0.5)          # 확신도 0.5 미만 제외
for t in texts:
    print(t.text, t.score, t.x0, t.y0, t.x1, t.y1, t.cx, t.cy)

print(raw_text(texts))     # OCR이 돌려준 그대로: 상자 하나 = 한 줄
print(to_text(texts))      # 좌표로 줄·문단을 정리한 텍스트
print(format_log("chart.png", texts, seconds=0))   # 웹 화면·명령줄과 같은 로그

en = OcrConfig(rec_model="en_PP-OCRv5_mobile_rec")   # 설정별로 엔진을 따로 만들어 재사용
texts = recognize("receipt.jpg", en)
```
- 반환 순서는 PaddleOCR이 돌려준 순서 그대로입니다 (대체로 위에서 아래).
- 이미지를 못 열면 `OcrImageError`가 납니다.
- 상자 하나는 "글자 줄 한 덩어리"입니다. 문장 단위가 아니고, 줄바꿈(`\n`)은 따로 나오지 않습니다.

## to_text 규칙
기준은 모두 글자 높이에 대한 비율이라 이미지 크기와 상관없습니다.
1) 같은 줄: 세로로 겹친 길이가 두 상자 중 낮은 쪽 높이의 `line_overlap`(기본 0.5) 이상이면 같은 줄. 자필처럼 y가 흔들려도 겹침으로 판단
2) 줄 안: 왼쪽부터 잇습니다. 상자 사이가 줄 높이의 `column_gap`배(기본 1.5)보다 넓으면 탭, 아니면 공백
3) 문단: 줄 사이 간격이 줄 높이의 `paragraph_gap`배(기본 1.0)보다 넓으면 빈 줄

한계
- 표 칸 사이가 좁으면 탭 대신 공백이 들어가 칸 구분이 섞일 수 있습니다.
- 줄이 크게 기울어진 사진, 여러 단으로 된 문서는 규칙만으로 부족합니다 (회전 보정 옵션이나 레이아웃 분석 필요).

## 설정 (OcrConfig)
- `det_model`: 글자 위치 찾기 모델. 기본 `PP-OCRv5_mobile_det` (`PP-OCRv5_server_det`는 크고 정확)
- `rec_model`: 글자 읽기 모델. 기본 `korean_PP-OCRv5_mobile_rec` (한국어+영어+숫자). 모델 이름을 주면 PaddleOCR의 `lang`은 무시되므로 언어는 이걸로 고름
- `doc_orientation`, `doc_unwarping`: 사진·스캔 문서의 회전 보정, 휘어짐 펴기. 기본 끔 (화면 캡처용)
- `textline_orientation`: 줄 단위 뒤집힘 보정. 기본 끔
- `enable_mkldnn`: CPU 가속. Paddle 3.3 조합에서 실행 오류가 있어 기본 끔

## 웹 화면
```bash
.venv/bin/python -m app.main
```
- http://localhost:8100 을 엽니다. 개발 중에는 `sh run.sh`(코드 고치면 자동 재시작)
- 포트 바꾸기: `PORT=8200 .venv/bin/python -m app.main`
- 이미지는 클릭, 끌어다 놓기, 붙여넣기로 올립니다. 확신도 기준과 인식 모델을 고를 수 있습니다.
- 텍스트 정리 탭: 왼쪽 "OCR 원본"(raw_text)과 오른쪽 "to_text 정리"를 나란히 비교합니다. 각각 복사 버튼이 있습니다.
- 로그 탭
  - print 로그: 한 줄에 반환 순서, 확신도, 위치, 글자. 기준 미만이면 앞에 `x`, 빨간색. JSON 버튼으로 원본 응답
  - 이미지 위 글자 상자: 상자 위 숫자가 반환 순서. 상자나 로그 줄에 마우스를 올리면 서로 표시
- 같은 로그를 서버 콘솔에도 print 합니다.
- OCR은 스레드풀에서 돌아서, 처리 중에도 다른 요청(화면, 상태 확인)에 바로 응답합니다.
- API 문서: http://localhost:8100/docs

## 명령줄
```bash
.venv/bin/local-ocr 이미지.png [--min-score 0.5] [--rec-model ...] [--json | --text]
```
- 기본은 print 로그, `--text`는 to_text 결과, `--json`은 상자 목록
- `python -m local_ocr`로도 실행됩니다.

## 테스트
```bash
.venv/bin/pytest
```
- 첫 실행 때 기본 모델을 내려받습니다.
- 한글 인식 테스트는 한글 글꼴(macOS 기본 글꼴 또는 Linux NanumGothic)이 없으면 건너뜁니다.

## Docker
```bash
docker build -t local-ocr .
```
웹 화면 (모델은 볼륨에 보관):
```bash
docker run -d --name local-ocr -p 8100:8100 -v local-ocr-models:/root/.paddlex local-ocr
```
명령줄 (현재 폴더의 이미지를 읽음):
```bash
docker run --rm -v local-ocr-models:/root/.paddlex -v "$PWD":/data local-ocr local-ocr --text /data/이미지.png
```

## 참고
- 모델 다운로드 서버: `PADDLE_PDX_MODEL_SOURCE`(기본 BOS), `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK`(기본 True)를 비어 있을 때만 넣음. 첫 다운로드 때만 의미 있음
- 엔진 하나는 동시에 한 요청만 처리합니다 (설정별 잠금).
