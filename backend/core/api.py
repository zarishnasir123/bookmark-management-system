import json
from functools import wraps

from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

# Items per page: 10 unless the request asks for another page_size (at most 50).
PAGE_SIZE = 10
MAX_PAGE_SIZE = 50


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


def page_link(request, number):
    """The same address as this request, but for another page number."""
    params = request.GET.copy()
    params['page'] = number
    return request.build_absolute_uri('?' + params.urlencode())


def paginate(request, items, to_dict, page_size=PAGE_SIZE):
    """Split items into pages and return one page, ready for JSON."""
    paginator = Paginator(items, page_size)
    # get_page() never fails: a bad number gives page 1, a too-big number the last page.
    page = paginator.get_page(request.GET.get('page'))

    results = []
    for item in page:
        results.append(to_dict(item))

    next_link = None
    if page.has_next():
        next_link = page_link(request, page.next_page_number())

    previous_link = None
    if page.has_previous():
        previous_link = page_link(request, page.previous_page_number())

    return {
        'count': paginator.count,
        'page': page.number,
        'pages': paginator.num_pages,
        'next': next_link,
        'previous': previous_link,
        'results': results,
    }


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
