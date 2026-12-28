# Stage 1: build the React 18 SPA
FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY workspace/frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY workspace/frontend/ ./
RUN npm run build

# Stage 2: FastAPI runtime serving the API and the built SPA
FROM python:3.12-slim
WORKDIR /app
COPY workspace/backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY workspace/backend/ ./backend/
COPY --from=frontend /build/dist ./frontend/dist
ENV FRONTEND_DIST=/app/frontend/dist
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=6 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=2)"
CMD ["uvicorn", "app:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
