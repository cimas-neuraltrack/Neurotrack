# ---- NeuroTrack Django web API ----
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY . .

EXPOSE 8000

# Run DB migrations, then serve the Django WSGI app
CMD ["sh", "-c", "python manage.py migrate && gunicorn Neurotrack.wsgi:application --bind 0.0.0.0:8000 --workers 2"]
