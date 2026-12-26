FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr libgomp1 gosu && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN useradd --create-home appuser && mkdir -p /app/data && chown -R appuser:appuser /app
EXPOSE 8000
CMD ["sh", "-c", "if [ -d /var/data ]; then chown appuser:appuser /var/data; fi; exec gosu appuser uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
