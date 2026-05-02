# Build stage for dependencies
FROM python:3.9-slim as builder

WORKDIR /app

# Install system dependencies for geospatial libraries
RUN apt-get update && apt-get install -y \
    build-essential \
    libgdal-dev \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY environment.yml .
RUN pip install --no-cache-dir \
    fastapi \
    uvicorn[standard] \
    earthengine-api \
    geemap \
    folium \
    rasterio \
    geopandas \
    scikit-learn \
    pandas \
    numpy \
    matplotlib \
    python-multipart \
    pydantic \
    python-dotenv \
    aiofiles \
    Pillow \
    requests \
    scipy \
    scikit-image \
    reportlab \
    torch --extra-index-url https://download.pytorch.org/whl/cpu

# Final stage
FROM python:3.9-slim

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.9/site-packages/ /usr/local/lib/python3.9/site-packages/
COPY --from=builder /usr/local/bin/ /usr/local/bin/

# Copy project files
COPY . .

# Create output directories
RUN mkdir -p outputs/maps outputs/reports data models

# Expose port
EXPOSE 8000

# Set environment variables
ENV PYTHONPATH="/app:/app/src:/app/config"
ENV PYTHONUNBUFFERED=1

# Command to run the application
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
