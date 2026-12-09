FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# OCR language models (Thai + English) for the PyMuPDF built-in Tesseract engine
COPY scripts ./scripts
RUN python scripts/download_tessdata.py /app/tessdata
ENV TESSDATA_PREFIX=/app/tessdata

COPY app ./app
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
