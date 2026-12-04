import uuid
from datetime import UTC, datetime

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import BlacklistedToken

ALGORITHM = 'HS256'
REQUIRED_FIELDS = ['user_id', 'type', 'jti', 'ver', 'iat', 'exp']


def make_token(user, kind, *, jti, refresh_jti=None):
    """Make a signed 'access' or 'refresh' token for this user."""
    if kind == 'access':
        lifetime = settings.ACCESS_TOKEN_LIFETIME
    else:
        lifetime = settings.REFRESH_TOKEN_LIFETIME

    now = timezone.now()
    payload = {
        'user_id': user.pk,
        'type': kind,
        'jti': jti,
        'ver': user.token_version,
        'iat': now,
        'exp': now + lifetime,
    }
    if refresh_jti is not None:
        payload['refresh_jti'] = refresh_jti
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def make_tokens(user):
    refresh_jti = uuid.uuid4().hex
    return {
        'access': make_token(user, 'access', jti=uuid.uuid4().hex, refresh_jti=refresh_jti),
        'refresh': make_token(user, 'refresh', jti=refresh_jti),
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
        defaults=revocation_fields(payload),
    )
    return created


def revocation_fields(payload):
    return {
        'user_id': payload['user_id'],
        'expires_at': datetime.fromtimestamp(payload['exp'], tz=UTC),
    }


def revoke_token_pair(access_token, refresh_token):
    access = decode_token(access_token)
    refresh = decode_token(refresh_token)
    if access is None or refresh is None:
        return False
    if (
        access['type'] != 'access'
        or refresh['type'] != 'refresh'
        or access['user_id'] != refresh['user_id']
        or access['ver'] != refresh['ver']
        or access.get('refresh_jti') != refresh['jti']
    ):
        return False

    tokens = [BlacklistedToken(jti=payload['jti'], **revocation_fields(payload))
              for payload in (access, refresh)]
    try:
        # A unique JTI lets logout and refresh race without consuming just one token.
        with transaction.atomic():
            BlacklistedToken.objects.bulk_create(tokens)
    except IntegrityError:
        if BlacklistedToken.objects.filter(jti__in=[token.jti for token in tokens]).exists():
            return False
        raise
    return True
