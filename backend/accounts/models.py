from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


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


class BlacklistedToken(models.Model):
    # A token that was logged out or already used. It must never work again.
    jti = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blacklisted_tokens'
    )
    expires_at = models.DateTimeField()
    blacklisted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.jti
