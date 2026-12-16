FROM node:22-alpine AS ui
WORKDIR /ui
COPY web/package*.json ./
RUN npm ci
COPY web/ .
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY encoder.py .
COPY docs/engine/minilm.onnx models/model_quantized.onnx
COPY docs/engine/tokenizer.json models/tokenizer.json
RUN python encoder.py
COPY *.py ./
COPY --from=ui /ui/dist web/dist
USER 10001
CMD ["sh","-c","exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"]
