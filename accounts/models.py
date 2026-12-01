from django.contrib.auth.models import AbstractUser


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
