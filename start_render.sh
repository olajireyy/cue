#!/bin/sh
set -eu

python manage.py migrate --noinput
exec gunicorn cue_web.wsgi:application \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers 1 \
  --threads 2 \
  --timeout 60 \
  --access-logfile - \
  --error-logfile -
