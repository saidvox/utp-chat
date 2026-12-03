FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CAMPUS_DB=/data/campus.sqlite3
RUN mkdir /data && chown 10001:10001 /data
COPY server.py store.py triage.py advisor.py chat.py ai.py guard.py ./
COPY web ./web
USER 10001:10001
EXPOSE 8080
CMD ["python", "server.py", "--host", "0.0.0.0"]
