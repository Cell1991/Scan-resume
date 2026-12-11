FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Neural PP-OCRv5 ONNX models (primary) + Tesseract fallback models
COPY scripts ./scripts
RUN python scripts/download_ocr_models.py /app/models/ocr \
 && python scripts/download_tessdata.py /app/tessdata
ENV OCR_MODELS_DIR=/app/models/ocr
ENV TESSDATA_PREFIX=/app/tessdata

COPY app ./app
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
