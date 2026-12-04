from django.contrib.auth.decorators import login_not_required
from django.http import JsonResponse
from django.views import defaults

from .api import allow_methods


@login_not_required
@allow_methods('GET')
def health(request):
    return JsonResponse({'status': 'ok'})


def not_found(request, exception):
    if request.path_info.startswith('/api/'):
        return JsonResponse({'error': 'Not found.'}, status=404)
    return defaults.page_not_found(request, exception)


def server_error(request):
    if request.path_info.startswith('/api/'):
        return JsonResponse({'error': 'Something went wrong on the server.'}, status=500)
    return defaults.server_error(request)
