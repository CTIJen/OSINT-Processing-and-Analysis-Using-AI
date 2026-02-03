# Dockerfile for Threat Intelligence Hunter
# Provides isolated environment for running the script

FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY threat_hunting_script_v2.py .
COPY config.yaml .

# Create necessary directories
RUN mkdir -p out .cache

# Create non-root user for security
RUN useradd -m -u 1000 threat-hunter && \
    chown -R threat-hunter:threat-hunter /app

# Switch to non-root user
USER threat-hunter

# Set default command
CMD ["python", "threat_hunting_script_v2.py"]

# Health check - verify config and dependencies are accessible
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import yaml; import openai; yaml.safe_load(open('config.yaml')); print('OK')"

# Labels
LABEL maintainer="93937324+CTIJen@users.noreply.github.com"
LABEL description="AI-powered threat intelligence monitoring and analysis"
LABEL version="1.0.0"




