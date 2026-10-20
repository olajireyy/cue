from django.contrib import admin
from django.conf import settings
from django.db import connection
from django.http import FileResponse, JsonResponse
from django.urls import path, include
from dashboard.cron import cron_tick
from dashboard.whatsapp_socket_api import socket_event


def live_view(_request):
    """Hosting probes must not wake the database just to check the web process."""
    return JsonResponse({'status': 'ok', 'service': 'cue'})


def health_view(_request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except Exception:
        return JsonResponse({'status': 'unavailable', 'service': 'cue', 'database': 'down'}, status=503)
    return JsonResponse({'status': 'ok', 'service': 'cue', 'database': 'up'})


def spa_view(_request):
    index = settings.BASE_DIR / 'frontend' / 'dist' / 'index.html'
    if not index.exists():
        return JsonResponse({'error': 'Frontend build is unavailable.'}, status=503)
    response = FileResponse(index.open('rb'), content_type='text/html')
    response['Cache-Control'] = 'no-cache'
    return response

urlpatterns = [
    path('api/live/', live_view, name='live'),
    path('api/health/', health_view, name='health'),
    path('api/internal/cron/tick/', cron_tick, name='cron_tick'),
    path('api/internal/whatsapp/socket/<int:user_id>/', socket_event, name='whatsapp_socket_event'),
    path('admin/', admin.site.urls),
]

if settings.CUE_SERVE_FRONTEND:
    spa_routes = (
        '', 'dashboard', 'login', 'register', 'forgot-password', 'reset-password', 'download',
        'inbox', 'schedule', 'upcoming', 'alarms', 'logs', 'history', 'rules',
        'integrations', 'settings', 'setup', 'scan', 'privacy', 'terms',
    )
    for route in spa_routes:
        urlpatterns.append(path(route, spa_view, name=f'spa_{route or "home"}'))
        if route:
            urlpatterns.append(path(f"{route}/", spa_view, name=f'spa_{route}_slash'))


urlpatterns.append(path('', include('dashboard.urls')))
