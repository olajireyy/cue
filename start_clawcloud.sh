#!/bin/sh
set -eu

python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py cue_restore_whatsapp || true

python manage.py cue_worker --interval 60 --alarm-interval 10 &

exec gunicorn cue_web.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers 1 \
  --threads 4 \
  --timeout 120
