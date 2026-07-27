FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .

COPY knowledge ./knowledge
COPY evaluation ./evaluation
COPY scripts ./scripts
RUN mkdir -p /app/data /app/charts

ENV CHATBI_DATABASE_PATH=/app/data/chatbi.duckdb
ENV CHATBI_CHARTS_DIR=/app/charts
ENV CHATBI_PUBLIC_BASE_URL=http://127.0.0.1:8000

EXPOSE 8000
CMD ["sh", "-c", "test -f \"$CHATBI_DATABASE_PATH\" || python scripts/init_database.py --database \"$CHATBI_DATABASE_PATH\"; uvicorn app.main:app --host 0.0.0.0 --port 8000"]
