FROM python:3.12-alpine
WORKDIR /app
COPY server.py /app/server.py
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=2s --start-period=3s --retries=2 \
  CMD python3 -c "import urllib.request, sys; r=urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2); sys.exit(0 if r.status==200 else 1)"
CMD ["python3", "/app/server.py"]
