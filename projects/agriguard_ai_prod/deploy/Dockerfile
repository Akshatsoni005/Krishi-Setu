FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libgdal-dev \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire project context
COPY . .

# Create output directories
RUN mkdir -p outputs/maps outputs/reports data models

EXPOSE 8000

ENV PYTHONPATH="/app:/app/src:/app/config"
ENV PYTHONUNBUFFERED=1

# Jetro deploy expects server.py to be the entry point
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
