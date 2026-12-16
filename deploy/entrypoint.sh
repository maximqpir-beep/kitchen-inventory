#!/bin/sh
set -eu
umask 077
python manage.py migrate --noinput
if [ "${IMPORT_LEGACY:-0}" = "1" ]; then
    python manage.py bootstrap_inventory
fi
exec gunicorn config.wsgi:application -c deploy/gunicorn.conf.py
