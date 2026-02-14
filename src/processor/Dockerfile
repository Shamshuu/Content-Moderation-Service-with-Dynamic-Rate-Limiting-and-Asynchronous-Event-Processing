# Use Python 3.11 slim image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    procps \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Health check - check if processor is running
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=3 \
    CMD pgrep -f 'python.*processor' || exit 1

# Run the processor
CMD ["python", "processor.py"]
