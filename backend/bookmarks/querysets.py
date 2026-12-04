from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

# The ?sort= choices of the bookmarks list.
BOOKMARK_ORDERS = {
    'newest': ['-created_at', '-id'],
    'oldest': ['created_at', 'id'],
    'updated': ['-updated_at', '-id'],
    'title': [Lower('title'), 'id'],
}

# The ?sort= choices of the public Explore list.
PUBLIC_ORDERS = {
    'newest': ['-shared_at', '-id'],
    'oldest': ['shared_at', 'id'],
    'title': [Lower('title'), 'id'],
}

# The ?sort= choices of the categories and tags lists. They need bookmark_count.
LABEL_ORDERS = {
    'name': [Lower('name')],
    'most_used': ['-bookmark_count', Lower('name')],
    'newest': ['-created_at', '-id'],
}


class OwnedQuerySet(models.QuerySet):
    def owned_by(self, user):
        if not user.is_authenticated:
            return self.none()
        return self.filter(owner=user)


class BookmarkQuerySet(OwnedQuerySet):
    def public(self):
        return self.filter(is_public=True)

    def with_relations(self):
        """Load every bookmark's category and tags in a fixed number of queries."""
        # select_related: the category comes in the same query (a JOIN).
        # prefetch_related: the tags of all these bookmarks come in one more query.
        return self.select_related('category').prefetch_related('tags')

    def search(self, text):
        """Bookmarks with every word of the text in the title, the URL, or the notes."""
        bookmarks = self
        for word in text.split():
            # Q(...) | Q(...) means "or". Each filter() call adds an "and".
            bookmarks = bookmarks.filter(
                Q(title__icontains=word) | Q(url__icontains=word) | Q(notes__icontains=word)
            )
        return bookmarks

    def sorted_by(self, sort, *, favorites_first=False):
        ordering = BOOKMARK_ORDERS[sort]
        if favorites_first:
            ordering = ['-is_favorite', *ordering]
        return self.order_by(*ordering)
