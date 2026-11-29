# No pip install step: the server uses only the Python standard library, so the build cannot fail on a package download.
FROM python:3.12-slim
WORKDIR /app
COPY backend ./backend
COPY frontend ./frontend
COPY data ./data
ENV PYTHONUNBUFFERED=1 PORT=8000 ASHA_DB_PATH=/data/asha.db
RUN mkdir -p /data
EXPOSE 8000
CMD ["python", "backend/server.py"]
