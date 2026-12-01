FROM python:3.11-slim

WORKDIR /app

# Ensure output is sent straight to terminal without buffering
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=3000
ENV DATABASE_PATH=/app/data/vyapaarvoice.db

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY . .

# Ensure data directory exists
RUN mkdir -p /app/data

EXPOSE 3000

CMD ["python", "run.py"]
