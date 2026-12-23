# Reproducible environment for PERF-104 (miniesc).
# The project is pure standard-library Python; the image only adds pytest.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY requirements-dev.txt /app/requirements-dev.txt
RUN pip install --no-cache-dir -r /app/requirements-dev.txt

COPY . /app

CMD ["python", "-m", "pytest", "-q"]
