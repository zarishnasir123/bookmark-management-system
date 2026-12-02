from django.http import JsonResponse

from .api import allow_methods


@allow_methods('GET')
def health(request):
    return JsonResponse({'status': 'ok'})


def not_found(request, exception):
    return JsonResponse({'error': 'Not found.'}, status=404)


def server_error(request):
    return JsonResponse({'error': 'Something went wrong on the server.'}, status=500)
