
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Install Python dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy Cloud Uploader Python files
COPY *.py ./

# Create SQLite data directory
RUN mkdir -p /app/data

# Default process: MQTT Consumer
CMD ["python", "-u", "mqtt_consumer.py"]
