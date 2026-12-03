from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from .querysets import BookmarkQuerySet, OwnedQuerySet

CATEGORY_COLORS = ['#3d8466', '#5b7fa6', '#8e6bb0', '#c28a4b', '#3f8f8f', '#b0607a']

# The longest name a category or tag can have.
LABEL_NAME_LENGTH = 50

# The longest notes a bookmark can have. The API form checks it, so no migration is needed.
NOTES_MAX_LENGTH = 5000


class OwnedLabel(models.Model):
    """A name that belongs to one user. Category and Tag are built on it."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=LABEL_NAME_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = OwnedQuerySet.as_manager()

    class Meta:
        abstract = True
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                Lower('name'),
                'owner',
                name='%(app_label)s_%(class)s_unique_name_per_owner',
                violation_error_message='You already have one with this name.',
            ),
        ]

    def __str__(self):
        return self.name


class Category(OwnedLabel):
    class Meta(OwnedLabel.Meta):
        verbose_name_plural = 'categories'

    @property
    def color(self):
        # Pick a color from the list, based on the id.
        index = (self.pk or 0) % len(CATEGORY_COLORS)
        return CATEGORY_COLORS[index]


class Tag(OwnedLabel):
    pass


class Bookmark(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookmarks'
    )
    title = models.CharField(max_length=200)
    url = models.URLField(
        'URL', max_length=2000, validators=[URLValidator(schemes=['http', 'https'])]
    )
    notes = models.TextField(blank=True)
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='bookmarks'
    )
    tags = models.ManyToManyField(Tag, blank=True, related_name='bookmarks')
    is_favorite = models.BooleanField('favorite', default=False)
    is_public = models.BooleanField('public', default=False)
    shared_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = BookmarkQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['owner', '-created_at'], name='bookmark_owner_newest_idx'),
            models.Index(fields=['is_public', '-shared_at'], name='bookmark_public_shared_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(title=''),
                name='bookmark_title_not_empty',
                violation_error_message='A bookmark needs a title.',
            ),
            models.CheckConstraint(
                condition=Q(url__istartswith='http://') | Q(url__istartswith='https://'),
                name='bookmark_url_http_or_https',
                violation_error_message='The URL must start with http:// or https://.',
            ),
        ]

    def __str__(self):
        return self.title

    def save(self, **kwargs):
        if self.is_public and self.shared_at is None:
            self.shared_at = timezone.now()
        if not self.is_public:
            self.shared_at = None

        # When only some fields are saved, save shared_at together with is_public.
        update_fields = kwargs.get('update_fields')
        if update_fields is not None and 'is_public' in update_fields:
            kwargs['update_fields'] = list(update_fields) + ['shared_at']
        super().save(**kwargs)

    def clean(self):
        super().clean()
        if self.category_id and self.owner_id and self.category.owner_id != self.owner_id:
            raise ValidationError({'category': 'Choose one of your own categories.'})

    @property
    def domain(self):
        return urlsplit(self.url).hostname or ''
