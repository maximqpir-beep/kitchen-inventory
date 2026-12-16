FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements*.txt ./
RUN pip install -r requirements-prod.txt \
    && groupadd --gid 10001 kitchen \
    && useradd --uid 10001 --gid kitchen --no-create-home \
       --shell /usr/sbin/nologin kitchen
COPY . .
RUN DJANGO_SETTINGS_MODULE=config.settings_build \
       python manage.py collectstatic --noinput \
    && mkdir -p /data /app/media \
    && chown -R kitchen:kitchen /data /app/media \
    && chmod 700 /data && chmod 755 /app/media \
    && chmod 555 /app/deploy/entrypoint.sh
USER 10001:10001
ENV DJANGO_SETTINGS_MODULE=config.settings_production \
    DJANGO_DB_PATH=/data/db.sqlite3 \
    DJANGO_MEDIA_ROOT=/app/media \
    GUNICORN_BIND=0.0.0.0:8000
EXPOSE 8000
ENTRYPOINT ["/app/deploy/entrypoint.sh"]
