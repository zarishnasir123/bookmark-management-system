from django.contrib.auth import get_user_model

from bookmarks.models import Bookmark, Category, Tag


def make_user(username='ali', password=None):
    return get_user_model().objects.create_user(username=username, password=password)


def make_category(owner, name='Django'):
    return Category.objects.create(owner=owner, name=name)


def make_tag(owner, name='login'):
    return Tag.objects.create(owner=owner, name=name)


def make_bookmark(owner, **fields):
    fields.setdefault('title', 'Django Login Tutorial')
    fields.setdefault('url', 'https://docs.djangoproject.com/en/6.1/topics/auth/')
    return Bookmark.objects.create(owner=owner, **fields)
