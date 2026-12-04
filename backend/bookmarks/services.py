from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.db.models.functions import Lower

from .models import Bookmark, Category, Tag
from .querysets import PUBLIC_ORDERS

DASHBOARD_SIZE = 6
PUBLIC_LIMIT = 60
TOO_MANY_REQUESTS = 'Too many requests. Wait a minute and try again.'


def find_same_link(user, url):
    """This user's bookmarks with the same link, with or without a slash at the end."""
    without_slash = url.rstrip('/')
    return Bookmark.objects.owned_by(user).filter(url__in=[without_slash, without_slash + '/'])


def find_or_make_tags(user, names):
    """This user's tags with these names, in any case. Missing ones are made."""
    tags = []
    for name in names:
        # Finds "Django" when "django" is sent, and makes a new tag only when none is found.
        # The _ is "was it made just now?", which we don't need.
        tag, _ = Tag.objects.get_or_create(owner=user, name__iexact=name, defaults={'name': name})
        tags.append(tag)
    return tags


def save_bookmark(form, user, *, tags_are_names=False):
    """Save the bookmark and its tags together: all or nothing."""
    with transaction.atomic():
        bookmark = form.save(commit=False)
        bookmark.owner = user
        bookmark.save()
        # set() adds the new tags and takes off the ones missing from the list.
        tags = form.cleaned_data['tags']
        if tags_are_names:
            tags = find_or_make_tags(user, tags)
        bookmark.tags.set(tags)
    return bookmark


def filtered_bookmarks(user, filters, *, favorites_first=False):
    """This user's bookmarks, with the search, filters, and sort from the address."""
    bookmarks = Bookmark.objects.owned_by(user).with_relations()
    if filters['q']:
        bookmarks = bookmarks.search(filters['q'])
    if filters['category']:
        bookmarks = bookmarks.filter(category=filters['category'])
    if filters['tag']:
        bookmarks = bookmarks.filter(tags__owner=user, tags__name__iexact=filters['tag'])
    if filters['visibility'] == 'private':
        bookmarks = bookmarks.filter(is_public=False)
    if filters['visibility'] == 'public':
        bookmarks = bookmarks.filter(is_public=True)
    return bookmarks.sorted_by(filters['sort'], favorites_first=favorites_first)


def labels_with_counts(model, user):
    """This user's categories or tags, A to Z, each with its number of bookmarks."""
    # annotate() counts in the same database query, not one query per label.
    # Lower(): "api" comes before "Django", whatever the capital letters.
    labels = model.objects.owned_by(user).annotate(
        bookmark_count=Count('bookmarks', filter=Q(bookmarks__owner=user)),
    )
    return labels.order_by(Lower('name'))


def save_label(label):
    """Save a category or tag. Returns False if the database finds a duplicate name."""
    try:
        # atomic() keeps the database usable after the error.
        with transaction.atomic():
            label.save()
    except IntegrityError:
        # Two requests at the same moment can both pass the form's check.
        return False
    return True


def dashboard_totals(user):
    """Every number on the dashboard, counted by the database from this user's data."""
    bookmarks = Bookmark.objects.owned_by(user)
    categories = Category.objects.owned_by(user)

    # One query counts all bookmarks and the public ones together.
    counts = bookmarks.aggregate(all=Count('id'), public=Count('id', filter=Q(is_public=True)))

    return {
        'bookmarks': counts['all'],
        'private': counts['all'] - counts['public'],
        'public': counts['public'],
        'categories': categories.count(),
        'tags': Tag.objects.owned_by(user).count(),
        # distinct(): a bookmark with three tags still counts once.
        'bookmarks_with_tags': bookmarks.filter(tags__isnull=False).distinct().count(),
        'categories_with_tags': categories.filter(bookmarks__tags__isnull=False).distinct().count(),
    }


def public_bookmarks():
    """Every public bookmark of every user, with the owner's name in the same query."""
    return Bookmark.objects.public().select_related('owner')


def dashboard_data(user):
    newest = Bookmark.objects.owned_by(user).with_relations().order_by('-created_at', '-id')
    most_used = labels_with_counts(Category, user).order_by('-bookmark_count', Lower('name'))
    return {
        'totals': dashboard_totals(user),
        'recent': newest[:DASHBOARD_SIZE],
        'top_categories': most_used[:DASHBOARD_SIZE],
    }


def filtered_public_bookmarks(filters):
    return public_bookmarks().search(filters['q']).order_by(*PUBLIC_ORDERS[filters['sort']])
