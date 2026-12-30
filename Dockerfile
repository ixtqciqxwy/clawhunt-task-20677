FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 API_HOST=0.0.0.0 API_PORT=8080
WORKDIR /app
COPY requirements.lock ./requirements.lock
RUN pip install --no-cache-dir -r requirements.lock
COPY buoyops ./buoyops
COPY db/init ./db/init
COPY fixtures ./fixtures
COPY instruction.md ./instruction.md
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --retries=12 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"
CMD ["python", "-m", "buoyops.main", "serve", "--host", "0.0.0.0", "--port", "8080"]
