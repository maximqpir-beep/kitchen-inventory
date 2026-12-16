"""Запуск: gunicorn config.wsgi:application -c deploy/gunicorn.conf.py."""

import os

bind = os.environ.get("GUNICORN_BIND", "127.0.0.1:8000")
workers = int(os.environ.get("GUNICORN_WORKERS", "2"))
threads = 2
timeout = 30
graceful_timeout = 30
keepalive = 5
accesslog = "-"
errorlog = "-"
# U — путь без query string; токены, пароли и тела запросов не логируются.
access_log_format = "%(h)s %(m)s %(U)s %(s)s %(L)s"
capture_output = True
