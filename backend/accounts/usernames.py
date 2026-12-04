from unicodedata import normalize

from django.db import models


def username_key(value):
    if value is None:
        return None
    return normalize('NFKC', normalize('NFKC', value).casefold())


class UsernameKey(models.Func):
    function = 'bookmark_username_key'
    arity = 1
    output_field = models.CharField()


def register_username_key(sender, connection, **kwargs):
    if connection.vendor == 'sqlite':
        connection.connection.create_function(UsernameKey.function, 1, username_key, deterministic=True)
