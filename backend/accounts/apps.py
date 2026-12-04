from django.apps import AppConfig
from django.db.backends.signals import connection_created


class AccountsConfig(AppConfig):
    name = 'accounts'

    def ready(self):
        from .emails import register_email_key
        from .usernames import register_username_key

        connection_created.connect(register_email_key)
        connection_created.connect(register_username_key)
