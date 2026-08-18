FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

ENV PYTHONPATH=/app
ENV MONGO_URI=mongodb://techgeo_admin:techgeo_secure_password_2026@mongodb:27017/
ENV POSTGRES_URI=postgresql://techgeo_admin:techgeo_secure_password_2026@postgres:5432/techgeo_db

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
