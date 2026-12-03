from django.db import IntegrityError, transaction
from django.db.models import Count
from django.db.models.functions import Lower
from django.http import HttpResponse, JsonResponse

from core.api import allow_methods, bad_json, form_errors, json_error, paginate, read_json

from .forms import DUPLICATE_NAME, BookmarkForm, CategoryForm, TagForm
from .models import Bookmark, Category, Tag
from .serializers import bookmark_to_dict, category_info, tag_info


def find_same_link(user, url):
    """This user's bookmarks with the same link, with or without a slash at the end."""
    without_slash = url.rstrip('/')
    return Bookmark.objects.owned_by(user).filter(url__in=[without_slash, without_slash + '/'])


@allow_methods('GET', 'POST')
def bookmark_list(request):
    if request.method == 'GET':
        # Favorites first, then the newest.
        bookmarks = (
            Bookmark.objects.owned_by(request.user)
            .select_related('category')
            .order_by('-is_favorite', '-created_at', '-id')
        )
        return JsonResponse(paginate(request, bookmarks, bookmark_to_dict))

    data = read_json(request)
    if data is None:
        return bad_json()

    form = BookmarkForm(data, user=request.user)
    if not form.is_valid():
        return form_errors(form)

    # Check before saving, or the new bookmark would find itself.
    already_saved = find_same_link(request.user, form.cleaned_data['url']).exists()

    bookmark = form.save(commit=False)
    bookmark.owner = request.user
    bookmark.save()

    answer = bookmark_to_dict(bookmark)
    answer['already_saved'] = already_saved
    return JsonResponse(answer, status=201)


@allow_methods('GET', 'PUT', 'PATCH', 'DELETE')
def bookmark_detail(request, pk):
    # Someone else's bookmark gives the same 404 as one that doesn't exist.
    bookmark = (
        Bookmark.objects.owned_by(request.user).select_related('category').filter(pk=pk).first()
    )
    if bookmark is None:
        return json_error('Bookmark not found.', 404)

    if request.method == 'GET':
        return JsonResponse(bookmark_to_dict(bookmark))

    if request.method == 'DELETE':
        bookmark.delete()
        return HttpResponse(status=204)

    data = read_json(request)
    if data is None:
        return bad_json()

    if request.method == 'PATCH':
        # Keep the saved values for the fields the request leaves out.
        current = {
            'title': bookmark.title,
            'url': bookmark.url,
            'notes': bookmark.notes,
            'category': bookmark.category_id,
            'is_favorite': bookmark.is_favorite,
        }
        current.update(data)
        data = current

    form = BookmarkForm(data, instance=bookmark, user=request.user)
    if not form.is_valid():
        return form_errors(form)

    bookmark = form.save()
    return JsonResponse(bookmark_to_dict(bookmark))


# Categories and tags work the same way, so the code below is shared by both.


def labels_with_counts(model, user):
    """This user's categories or tags, A to Z, each with its number of bookmarks."""
    # annotate() counts in the same database query, not one query per label.
    # Lower(): "api" comes before "Django", whatever the capital letters.
    labels = model.objects.owned_by(user).annotate(bookmark_count=Count('bookmarks'))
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


def label_list(request, model, form_class, to_dict):
    if request.method == 'GET':
        labels = labels_with_counts(model, request.user)
        return JsonResponse(paginate(request, labels, to_dict))

    data = read_json(request)
    if data is None:
        return bad_json()

    form = form_class(data, user=request.user)
    if not form.is_valid():
        return form_errors(form)

    label = form.save(commit=False)
    label.owner = request.user
    if not save_label(label):
        return json_error('Some fields are wrong.', 400, {'name': [DUPLICATE_NAME]})

    # Read it back with its bookmark count (0 for a new one).
    label = labels_with_counts(model, request.user).get(pk=label.pk)
    return JsonResponse(to_dict(label), status=201)


def label_detail(request, pk, model, form_class, to_dict):
    label = labels_with_counts(model, request.user).filter(pk=pk).first()
    if label is None:
        # verbose_name is the model's name in words, like "category".
        return json_error(f'{model._meta.verbose_name.capitalize()} not found.', 404)

    if request.method == 'GET':
        return JsonResponse(to_dict(label))

    if request.method == 'DELETE':
        # Bookmarks stay: a category's bookmarks get no category, a tag is just removed.
        label.delete()
        return HttpResponse(status=204)

    data = read_json(request)
    if data is None:
        return bad_json()

    # Keep the saved name if the request leaves it out.
    current = {'name': label.name}
    current.update(data)

    form = form_class(current, instance=label, user=request.user)
    if not form.is_valid():
        return form_errors(form)

    label = form.save(commit=False)
    if not save_label(label):
        return json_error('Some fields are wrong.', 400, {'name': [DUPLICATE_NAME]})

    label = labels_with_counts(model, request.user).get(pk=label.pk)
    return JsonResponse(to_dict(label))


@allow_methods('GET', 'POST')
def category_list(request):
    return label_list(request, Category, CategoryForm, category_info)


@allow_methods('GET', 'PATCH', 'DELETE')
def category_detail(request, pk):
    return label_detail(request, pk, Category, CategoryForm, category_info)


@allow_methods('GET', 'POST')
def tag_list(request):
    return label_list(request, Tag, TagForm, tag_info)


@allow_methods('GET', 'PATCH', 'DELETE')
def tag_detail(request, pk):
    return label_detail(request, pk, Tag, TagForm, tag_info)
