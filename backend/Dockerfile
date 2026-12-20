FROM python:3.12-slim

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY frontend /app/frontend
COPY ml/results/ /app/ml/results/
COPY ml/artifacts/oulad_risk_model.joblib /app/ml/artifacts/oulad_risk_model.joblib

ENV PYTHONPATH=/app/backend

EXPOSE 8000

CMD ["sh", "-c", "python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

