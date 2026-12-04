from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models

from .usernames import UsernameKey, username_key


class UserManager(DjangoUserManager):
    def matching_username(self, username):
        return self.alias(normalized_username=UsernameKey('username')).filter(
            normalized_username=username_key(username),
        )

    def get_by_natural_key(self, username):
        return self.matching_username(username).get()

    async def aget_by_natural_key(self, username):
        return await self.matching_username(username).aget()


class User(AbstractUser):
    """The user account for this project.

    Right now it is exactly the same as Django's built-in user:
    username, password, email, first and last name, and so on.

    Why make our own copy on day one?
    Django advises it for every new project. If we ever need a new
    field (for example a profile picture), it is one small change here.
    Switching to a custom user model AFTER the first migrate is very hard,
    because every table that points to a user would have to change.
    """

    # Goes up by one when the password changes, so every old token stops working.
    token_version = models.PositiveIntegerField(default=0)

    objects = UserManager()

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                UsernameKey('username'), name='accounts_user_username_unicode_unique',
                violation_error_message='A user with that username already exists.',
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
