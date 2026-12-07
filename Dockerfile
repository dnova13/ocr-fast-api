FROM python:3.11-slim

# PaddleOCR(OpenCV)가 쓰는 시스템 라이브러리
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY local_ocr ./local_ocr
RUN pip install --no-cache-dir ".[web]"
COPY app ./app

# 모델은 첫 요청 때 /root/.paddlex 에 내려받습니다. 볼륨으로 붙이면 다시 받지 않습니다.
VOLUME ["/root/.paddlex"]
EXPOSE 8100

# 기본: 웹 화면(0.0.0.0:8100). 명령줄로 쓰려면 실행할 때 명령을 바꿉니다 (README 참고).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8100"]
