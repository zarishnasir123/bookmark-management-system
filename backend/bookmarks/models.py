from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models, router
from django.db.models import Q
from django.db.models.functions import Lower
from django.db.models.signals import m2m_changed
from django.dispatch import receiver
from django.utils import timezone

from .querysets import BookmarkQuerySet, OwnedQuerySet

CATEGORY_COLORS = ['#3d8466', '#5b7fa6', '#8e6bb0', '#c28a4b', '#3f8f8f', '#b0607a']

# The longest name a category or tag can have.
LABEL_NAME_LENGTH = 50

# The longest notes a bookmark can have. The API form checks it, so no migration is needed.
NOTES_MAX_LENGTH = 5000
OWNER_FIELDS = {'owner', 'owner_id'}
CATEGORY_FIELDS = {'category', 'category_id'}


def validate_unchanged_owner(instance, using):
    if instance.pk is None:
        return
    stored = type(instance)._base_manager.using(using).filter(pk=instance.pk)
    if stored.exclude(owner_id=instance.owner_id).exists():
        raise ValidationError({'owner': 'The owner of an existing record cannot change.'})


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

    def save(self, **kwargs):
        fields = kwargs.get('update_fields')
        if fields is None or OWNER_FIELDS.intersection(fields):
            using = kwargs.get('using') or router.db_for_write(type(self), instance=self)
            validate_unchanged_owner(self, using)
        super().save(**kwargs)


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
        update_fields = kwargs.get('update_fields')
        if update_fields is None or (OWNER_FIELDS | CATEGORY_FIELDS).intersection(update_fields):
            using = kwargs.get('using') or router.db_for_write(type(self), instance=self)
            validate_unchanged_owner(self, using)
            if update_fields is None or CATEGORY_FIELDS.intersection(update_fields):
                self.validate_category_owner(using)

        if self.is_public and self.shared_at is None:
            self.shared_at = timezone.now()
        if not self.is_public:
            self.shared_at = None

        # When only some fields are saved, save shared_at together with is_public.
        if update_fields is not None and 'is_public' in update_fields:
            kwargs['update_fields'] = list(update_fields) + ['shared_at']
        super().save(**kwargs)

    def clean(self):
        super().clean()
        self.validate_category_owner(self._state.db)

    def validate_category_owner(self, using):
        if self.category_id is None or self.owner_id is None:
            return
        category = Category.objects.using(using).filter(pk=self.category_id)
        if category.exclude(owner_id=self.owner_id).exists():
            raise ValidationError({'category': 'Choose one of your own categories.'})

    @property
    def domain(self):
        return urlsplit(self.url).hostname or ''


@receiver(m2m_changed, sender=Bookmark.tags.through)
def validate_tag_owners(sender, instance, action, model, pk_set, using, **kwargs):
    if action != 'pre_add' or not pk_set:
        return
    source = type(instance)._base_manager.using(using)
    owner_id = source.values_list('owner_id', flat=True).get(pk=instance.pk)
    targets = model._base_manager.using(using).filter(pk__in=pk_set)
    if targets.exclude(owner_id=owner_id).exists():
        raise ValidationError({'tags': 'Choose tags belonging to the bookmark owner.'})
