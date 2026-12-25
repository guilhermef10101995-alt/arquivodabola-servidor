FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py *.json ./
ENV STATE_FILE=/tmp/state.json PYTHONUNBUFFERED=1
CMD ["python", "server.py"]
