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


def bookmark_to_dict(bookmark):
    return {
        'id': bookmark.pk,
        'title': bookmark.title,
        'url': bookmark.url,
        'domain': bookmark.domain,
        'notes': bookmark.notes,
        'category': category_to_dict(bookmark.category),
        'is_favorite': bookmark.is_favorite,
        'is_public': bookmark.is_public,
        'shared_at': to_iso(bookmark.shared_at),
        'created_at': to_iso(bookmark.created_at),
        'updated_at': to_iso(bookmark.updated_at),
    }
