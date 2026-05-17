FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# No EXPOSE needed because it doesn't receive HTTP traffic
CMD ["python", "-u", "main.py"]