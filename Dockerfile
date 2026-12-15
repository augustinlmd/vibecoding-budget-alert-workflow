FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "mistralai-workflows>=3.10" "pydantic>=2" "httpx>=0.27"
COPY worker_entry.py ./
COPY workflows ./workflows
CMD ["python", "worker_entry.py"]
