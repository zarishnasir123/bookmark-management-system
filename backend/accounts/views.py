from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.models import update_last_login
from django.http import JsonResponse

from core.api import allow_methods, bad_json, form_errors, json_error, read_json
from core.ratelimit import too_many_tries

from .forms import MeForm, RegisterForm
from .tokens import blacklist, make_tokens, read_token

TOO_MANY_TRIES = 'Too many tries. Wait a minute and try again.'


def user_to_dict(user):
    return {
        'id': user.pk,
        'username': user.username,
        'email': user.email,
        'date_joined': user.date_joined.isoformat(),
    }


@login_not_required
@allow_methods('POST')
def register(request):
    if too_many_tries(request, 'register'):
        return json_error(TOO_MANY_TRIES, 429)

    data = read_json(request)
    if data is None:
        return bad_json()

    form = RegisterForm(data)
    if not form.is_valid():
        return form_errors(form)

    user = form.save()
    return JsonResponse(user_to_dict(user), status=201)


@login_not_required
@allow_methods('POST')
def login(request):
    if too_many_tries(request, 'login'):
        return json_error(TOO_MANY_TRIES, 429)

    data = read_json(request)
    if data is None:
        return bad_json()

    form = AuthenticationForm(request, data=data)
    if not form.is_valid():
        # One general message, so nobody learns which usernames exist.
        if form.non_field_errors():
            return json_error('Wrong username or password.', 401)
        return form_errors(form)

    user = form.get_user()
    update_last_login(None, user)
    return JsonResponse(make_tokens(user))


@login_not_required
@allow_methods('POST')
def refresh(request):
    data = read_json(request)
    if data is None:
        return bad_json()

    token = data.get('refresh', '')
    user = read_token(token, 'refresh')
    # blacklist() is False if another request used this token first.
    if user is None or not blacklist(token):
        return json_error('This refresh token is not valid. Log in again.', 401)

    return JsonResponse(make_tokens(user))


@allow_methods('POST')
def logout(request):
    data = read_json(request)
    if data is None:
        return bad_json()

    refresh_token = data.get('refresh')
    if not refresh_token:
        return json_error('Send your refresh token, so it can be cancelled too.', 400)

    blacklist(request.token)
    if read_token(refresh_token, 'refresh') == request.user:
        blacklist(refresh_token)
    return JsonResponse({'message': 'You are logged out.'})


@allow_methods('GET', 'PATCH')
def me(request):
    if request.method == 'GET':
        return JsonResponse(user_to_dict(request.user))

    data = read_json(request)
    if data is None:
        return bad_json()

    # Keep the fields that the request leaves out.
    changes = {'username': request.user.username, 'email': request.user.email}
    changes.update(data)

    form = MeForm(changes, instance=request.user)
    if not form.is_valid():
        return form_errors(form)

    user = form.save()
    return JsonResponse(user_to_dict(user))


@allow_methods('POST')
def change_password(request):
    if too_many_tries(request, 'password'):
        return json_error(TOO_MANY_TRIES, 429)

    data = read_json(request)
    if data is None:
        return bad_json()

    form = PasswordChangeForm(request.user, data)
    if not form.is_valid():
        return form_errors(form)

    user = form.save(commit=False)
    # A new version makes every old token stop working, on every device.
    user.token_version += 1
    user.save()
    return JsonResponse(make_tokens(user))
