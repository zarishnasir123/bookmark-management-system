import uuid
from datetime import UTC, datetime

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import BlacklistedToken

ALGORITHM = 'HS256'
REQUIRED_FIELDS = ['user_id', 'type', 'jti', 'ver', 'iat', 'exp']


def make_token(user, kind):
    """Make a signed 'access' or 'refresh' token for this user."""
    if kind == 'access':
        lifetime = settings.ACCESS_TOKEN_LIFETIME
    else:
        lifetime = settings.REFRESH_TOKEN_LIFETIME

    now = timezone.now()
    payload = {
        'user_id': user.pk,
        'type': kind,
        'jti': uuid.uuid4().hex,
        'ver': user.token_version,
        'iat': now,
        'exp': now + lifetime,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def make_tokens(user):
    return {
        'access': make_token(user, 'access'),
        'refresh': make_token(user, 'refresh'),
    }


def decode_token(token):
    """Return the token's payload if its signature and expiry are fine, else None."""
    try:
        # Only HS256 is allowed, so an "unsigned" token can never pass.
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM],
            options={'require': REQUIRED_FIELDS},
        )
    except jwt.InvalidTokenError:
        return None


def read_token(token, kind):
    """Return the user of a valid token of this kind, or None."""
    payload = decode_token(token)
    if payload is None or payload['type'] != kind:
        return None

    if BlacklistedToken.objects.filter(jti=payload['jti']).exists():
        return None

    User = get_user_model()
    user = User.objects.filter(pk=payload['user_id'], is_active=True).first()
    if user is None or user.token_version != payload['ver']:
        return None
    return user


def blacklist(token):
    """Make a token stop working. Returns False if it was already blacklisted."""
    payload = decode_token(token)
    if payload is None:
        return False

    _, created = BlacklistedToken.objects.get_or_create(
        jti=payload['jti'],
        defaults={
            'user_id': payload['user_id'],
            'expires_at': datetime.fromtimestamp(payload['exp'], tz=UTC),
        },
    )
    return created
