web: gunicorn cue_web.wsgi:application --bind 0.0.0.0:$PORT --workers 3 --timeout 60
worker: python manage.py cue_worker --interval 60 --alarm-interval 10
