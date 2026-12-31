FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install runtime dependencies from backend/requirements.txt
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip \
    && pip install -r /app/backend/requirements.txt

# Copy backend application plus referenced repo-root datasets/contracts
# so REPO_ROOT-relative paths (e.g. datasets/gis/scenarios) resolve identically.
COPY backend /app/backend
COPY datasets /app/datasets
COPY contracts /app/contracts

# Ensure persistent upload directory exists for /api/v1/live-media
RUN mkdir -p /app/backend/media/uploads

WORKDIR /app/backend

ENV PORT=8000
EXPOSE 8000

# Shell form expands $PORT provided by Railway/Render/container platforms
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
