FROM python:3.12-alpine
WORKDIR /app
RUN apk add --no-cache libpq
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py
EXPOSE 8103
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8103"]
