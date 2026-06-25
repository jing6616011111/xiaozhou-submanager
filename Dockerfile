FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SUBMANAGER_DB=/data/app.sqlite3

WORKDIR /app

RUN groupadd --system submanager \
    && useradd --system --gid submanager --home-dir /app --shell /usr/sbin/nologin submanager \
    && mkdir -p /data \
    && chown -R submanager:submanager /app /data

COPY --chown=submanager:submanager submanager/ /app/submanager/
COPY --chown=submanager:submanager deploy/docker_entrypoint.py /app/docker_entrypoint.py

EXPOSE 8819

ENTRYPOINT ["python", "/app/docker_entrypoint.py"]
CMD ["python", "-m", "submanager", "--host", "0.0.0.0", "--port", "8819", "--db-path", "/data/app.sqlite3"]
