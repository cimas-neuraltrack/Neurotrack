# ---- NeuroTrack Django web API ----
FROM python:3.12-slim

# Create non-root user
RUN groupadd -r appuser --gid=999 && \
    useradd -r -g appuser --uid=999 --home-dir=/app --shell=/bin/bash appuser

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source and set ownership
COPY --chown=appuser:appuser . .

USER appuser

EXPOSE 8000

# Run DB migrations, then serve the Django WSGI app
CMD ["sh", "-c", "python manage.py migrate && gunicorn Neurotrack.wsgi:application --bind 0.0.0.0:8000 --workers 2"]
