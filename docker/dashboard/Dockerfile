# Build context is repo root (see docker-compose.yml), so paths below are
# relative to the project root, not this docker/ folder.
FROM python:3.11-slim

WORKDIR /app
COPY dashboard/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY dashboard/app.py .

EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]
