FROM python:3.14-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY scripts ./scripts
COPY sql ./sql
COPY config ./config

RUN pip install --no-cache-dir .

CMD ["python", "scripts/generate_docker_credentials.py"]