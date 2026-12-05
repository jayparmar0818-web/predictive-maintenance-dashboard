FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLCONFIGDIR=/tmp/matplotlib
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && useradd --create-home appuser
COPY shared shared
COPY simulator simulator
COPY ml ml
COPY backend backend
COPY webhook_receiver webhook_receiver
RUN mkdir -p data ml/artifacts && chown -R appuser:appuser /app
USER appuser
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
