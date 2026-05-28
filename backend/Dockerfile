# ── Backend: FastAPI + Uvicorn ──────────────────────────────────────────────
FROM python:3.11-slim

# Avoid .pyc files and enable unbuffered logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first (leverages Docker layer caching)
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire backend package
COPY . ./backend/

# paper_trading.log lives at the project root in the original setup;
# we keep it writable inside the container via a volume.
RUN touch /app/paper_trading.log

EXPOSE 8000

# Run uvicorn from /app so relative imports resolve correctly
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
