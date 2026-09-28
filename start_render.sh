#!/bin/sh
set -eu

python manage.py migrate --noinput
# Start saved socket workers in the background; their persistence requests wait
# for Gunicorn to become ready. Browser workers are not used in this image.
if [ "${CUE_WHATSAPP_TRANSPORT:-socket}" = "socket" ]; then
  python manage.py cue_restore_whatsapp &
fi
exec gunicorn cue_web.wsgi:application \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers 1 \
  --threads 2 \
  --timeout 60 \
  --access-logfile - \
  --error-logfile -
