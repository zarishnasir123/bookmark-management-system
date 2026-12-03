"""Plain functions that turn our models into dicts for JsonResponse."""


def to_iso(value):
    if value is None:
        return None
    return value.isoformat()


def category_to_dict(category):
    if category is None:
        return None
    return {'id': category.pk, 'name': category.name, 'color': category.color}


def category_info(category):
    """A category with its number of bookmarks. Needs .annotate(bookmark_count=...)."""
    data = category_to_dict(category)
    data['bookmark_count'] = category.bookmark_count
    return data


def tag_info(tag):
    """A tag with its number of bookmarks. Needs .annotate(bookmark_count=...)."""
    return {'id': tag.pk, 'name': tag.name, 'bookmark_count': tag.bookmark_count}


def tag_names(bookmark):
    """The bookmark's tag names, A to Z in any case."""
    names = []
    # .all() uses the tags from prefetch_related(). An order_by() would run a new query.
    for tag in bookmark.tags.all():
        names.append(tag.name)
    return sorted(names, key=str.lower)


def bookmark_to_dict(bookmark):
    return {
        'id': bookmark.pk,
        'title': bookmark.title,
        'url': bookmark.url,
        'domain': bookmark.domain,
        'notes': bookmark.notes,
        'category': category_to_dict(bookmark.category),
        'tags': tag_names(bookmark),
        'is_favorite': bookmark.is_favorite,
        'is_public': bookmark.is_public,
        'shared_at': to_iso(bookmark.shared_at),
        'created_at': to_iso(bookmark.created_at),
        'updated_at': to_iso(bookmark.updated_at),
    }


def public_bookmark_to_dict(bookmark):
    """Only what the SRS allows on a public page: no email, no category, no tags."""
    return {
        'id': bookmark.pk,
        'title': bookmark.title,
        'url': bookmark.url,
        'domain': bookmark.domain,
        'notes': bookmark.notes,
        'owner': bookmark.owner.username,
        'shared_at': to_iso(bookmark.shared_at),
    }
