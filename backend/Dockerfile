FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN useradd --create-home --uid 10001 pilot
COPY requirements.lock .
RUN pip install -r requirements.lock
COPY fetch_runtime.py .
RUN python fetch_runtime.py
COPY --chown=pilot:pilot . .
USER pilot
EXPOSE 8000
CMD ["sh","-c","alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
