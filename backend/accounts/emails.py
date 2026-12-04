from django.db import models

DUPLICATE_EMAIL = 'This email address is already in use.'


def email_key(value):
    if value is None:
        return None
    return value.strip().casefold() or None


class EmailKey(models.Func):
    function = 'bookmark_email_key'
    arity = 1
    output_field = models.CharField()


def register_email_key(sender, connection, **kwargs):
    if connection.vendor == 'sqlite':
        connection.connection.create_function(EmailKey.function, 1, email_key, deterministic=True)
