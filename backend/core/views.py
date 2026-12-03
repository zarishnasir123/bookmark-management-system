from django.contrib.auth.decorators import login_not_required
from django.http import JsonResponse

from .api import allow_methods


@login_not_required
@allow_methods('GET')
def health(request):
    return JsonResponse({'status': 'ok'})


def not_found(request, exception):
    return JsonResponse({'error': 'Not found.'}, status=404)


def server_error(request):
    return JsonResponse({'error': 'Something went wrong on the server.'}, status=500)
