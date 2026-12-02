from django.db import models


class OwnedQuerySet(models.QuerySet):
    def owned_by(self, user):
        if not user.is_authenticated:
            return self.none()
        return self.filter(owner=user)


class BookmarkQuerySet(OwnedQuerySet):
    def public(self):
        return self.filter(is_public=True)
