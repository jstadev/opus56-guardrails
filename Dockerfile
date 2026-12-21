FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 HOST=0.0.0.0 PORT=8056
WORKDIR /app
COPY . .
USER nobody
EXPOSE 8056
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s CMD ["python3", "-c", "import os, urllib.request as u; u.urlopen(f\"http://127.0.0.1:{os.environ['PORT']}/api/health\", timeout=2)"]
CMD ["python3", "server.py"]
