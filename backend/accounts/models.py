from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models

from .emails import DUPLICATE_EMAIL, EmailKey, email_key
from .usernames import UsernameKey, username_key


class UserManager(DjangoUserManager):
    def matching_username(self, username):
        return self.alias(normalized_username=UsernameKey('username')).filter(
            normalized_username=username_key(username),
        )

    def matching_email(self, email):
        return self.alias(normalized_email=EmailKey('email')).filter(
            normalized_email=email_key(email),
        )

    def get_by_natural_key(self, username):
        return self.matching_username(username).get()

    async def aget_by_natural_key(self, username):
        return await self.matching_username(username).aget()


class User(AbstractUser):
    """Django user with normalized account identifiers and token revocation state."""

    # Goes up by one when the password changes, so every old token stops working.
    token_version = models.PositiveIntegerField(default=0)

    objects = UserManager()

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                UsernameKey('username'), name='accounts_user_username_unicode_unique',
                violation_error_message='A user with that username already exists.',
            ),
            # Empty emails normalize to NULL, so multiple accounts may omit them.
            models.UniqueConstraint(
                EmailKey('email'), name='accounts_user_email_unique',
                violation_error_message=DUPLICATE_EMAIL,
            ),
        ]


class BlacklistedToken(models.Model):
    # A token that was logged out or already used. It must never work again.
    jti = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blacklisted_tokens'
    )
    expires_at = models.DateTimeField(db_index=True)
    blacklisted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.jti
