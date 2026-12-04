FROM python:3.12-slim-bookworm

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-runtime.txt .
RUN pip install --no-cache-dir -r requirements-runtime.txt

COPY app ./app
COPY data/vision_cnn.onnx data/vision_cnn_meta.json data/africa_ehr_index.json data/app_release.json ./data/
COPY data/face_detection_yunet.onnx data/photo_check.onnx data/photo_check_bank.npy data/photo_check_meta.json ./data/

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
