FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies in a separate layer so they're cached across rebuilds
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY blocket_watcher/ ./blocket_watcher/
COPY main.py .

# Persistent data directory — mount a volume here
RUN mkdir -p /data

# Non-root user
RUN adduser --disabled-password --gecos "" appuser \
    && chown -R appuser:appuser /app /data
USER appuser

# Default DB location inside the container (override with DB_PATH env var)
ENV DB_PATH=/data/blocket_watcher.db

CMD ["python", "main.py", "run"]
