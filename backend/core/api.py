import json
from functools import wraps

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt


def json_error(message, status, details=None):
    data = {'error': message}
    if details:
        data['details'] = details
    return JsonResponse(data, status=status)


def form_errors(form):
    """Send a form's errors back as JSON, like {"title": ["This field is required."]}."""
    details = {}
    for field, errors in form.errors.items():
        details[field] = list(errors)
    return json_error('Some fields are wrong.', 400, details)


def bad_json():
    return json_error('Send a JSON object in the request body.', 400)


def read_json(request):
    """Return the request body as a dict, or None if it is not a JSON object."""
    try:
        data = json.loads(request.body or b'{}')
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    return data


def allow_methods(*methods):
    """Let only these HTTP methods in. Others get a JSON 405 answer."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                response = json_error(f'{request.method} is not allowed here.', 405)
                response['Allow'] = ', '.join(methods)
                return response
            return view(request, *args, **kwargs)

        # The API uses tokens in a header, not cookies, so it needs no CSRF token.
        return csrf_exempt(wrapper)

    return decorator
