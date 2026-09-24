from django.contrib import admin
from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.urls import path, include


def health_view(_request):
    return JsonResponse({'status': 'ok', 'service': 'cue'})


def spa_view(_request):
    index = settings.BASE_DIR / 'frontend' / 'dist' / 'index.html'
    if not index.exists():
        return JsonResponse({'error': 'Frontend build is unavailable.'}, status=503)
    return FileResponse(index.open('rb'), content_type='text/html')

urlpatterns = [
    path('api/health/', health_view, name='health'),
    path('admin/', admin.site.urls),
]

if settings.CUE_SERVE_FRONTEND:
    for route in ('', 'login', 'register', 'inbox', 'schedule', 'upcoming', 'alarms',
                  'logs', 'history', 'rules', 'integrations', 'settings'):
        urlpatterns.append(path(route, spa_view, name=f'spa_{route or "home"}'))

urlpatterns.append(path('', include('dashboard.urls')))
