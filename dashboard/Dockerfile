FROM python:3.11-slim

WORKDIR /app

COPY agent/requirements.txt ./agent-requirements.txt
COPY dashboard/requirements.txt ./dashboard-requirements.txt
RUN pip install --no-cache-dir -r agent-requirements.txt -r dashboard-requirements.txt

COPY agent/ ./agent/
COPY dashboard/ ./dashboard/

WORKDIR /app/dashboard
ENV PYTHONPATH=/app/agent

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7000"]
