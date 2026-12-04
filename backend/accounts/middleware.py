from django.contrib.auth.models import AnonymousUser

from core.api import json_error

from .tokens import read_token


class TokenAuthMiddleware:
    """On /api/ addresses, find the user from the access token.

    Every API view needs a valid token, unless it is marked with
    Django's @login_not_required.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not request.path_info.startswith('/api/'):
            return None

        # On the API only tokens count, never the admin's login session.
        request.user = AnonymousUser()
        request.token = None

        header = request.headers.get('Authorization', '')
        if header.startswith('Bearer '):
            token = header.removeprefix('Bearer ').strip()
            user = read_token(token, 'access')
            if user is not None:
                request.user = user
                request.token = token

        # @login_not_required sets login_required = False on a view.
        needs_login = getattr(view_func, 'login_required', True)
        if needs_login and not request.user.is_authenticated:
            response = json_error('Log in first: send a valid access token.', 401)
            response['WWW-Authenticate'] = 'Bearer'
            return response
        return None
