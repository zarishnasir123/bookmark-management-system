from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache

from core.api import allow_methods, bad_json, form_errors, json_error, paginate, read_json
from core.ratelimit import too_many_tries

from .forms import (
    DUPLICATE_NAME,
    BookmarkFilterForm,
    BookmarkForm,
    CategoryForm,
    LabelFilterForm,
    PublicFilterForm,
    TagForm,
)
from .models import Bookmark, Category, Tag
from .querysets import LABEL_ORDERS
from .serializers import (
    bookmark_to_dict,
    category_info,
    public_bookmark_to_dict,
    tag_info,
    tag_names,
)
from .services import (
    PUBLIC_LIMIT,
    TOO_MANY_REQUESTS,
    dashboard_data,
    filtered_bookmarks,
    filtered_public_bookmarks,
    find_same_link,
    labels_with_counts,
    public_bookmarks,
    save_bookmark,
    save_label,
)


@allow_methods('GET', 'POST')
def bookmark_list(request):
    if request.method == 'GET':
        form = BookmarkFilterForm(request.GET, user=request.user)
        if not form.is_valid():
            return form_errors(form)
        bookmarks = filtered_bookmarks(request.user, form.cleaned_data, favorites_first=True)
        page_size = form.cleaned_data['page_size']
        return JsonResponse(paginate(request, bookmarks, bookmark_to_dict, page_size))

    data = read_json(request)
    if data is None:
        return bad_json()

    form = BookmarkForm(data, user=request.user)
    if not form.is_valid():
        return form_errors(form)

    # Check before saving, or the new bookmark would find itself.
    already_saved = find_same_link(request.user, form.cleaned_data['url']).exists()

    bookmark = save_bookmark(form, request.user, tags_are_names=True)

    answer = bookmark_to_dict(bookmark)
    answer['already_saved'] = already_saved
    return JsonResponse(answer, status=201)


@allow_methods('GET', 'PUT', 'PATCH', 'DELETE')
def bookmark_detail(request, pk):
    # Someone else's bookmark gives the same 404 as one that doesn't exist.
    bookmark = Bookmark.objects.owned_by(request.user).with_relations().filter(pk=pk).first()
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
            'is_public': bookmark.is_public,
            'tags': tag_names(bookmark),
        }
        current.update(data)
        data = current

    form = BookmarkForm(data, instance=bookmark, user=request.user)
    if not form.is_valid():
        return form_errors(form)

    bookmark = save_bookmark(form, request.user, tags_are_names=True)
    return JsonResponse(bookmark_to_dict(bookmark))


# Categories and tags work the same way, so the code below is shared by both.


def add_used_in(tags, user):
    """Add "used_in" to each tag: the categories of the bookmarks it is on."""
    tag_ids = []
    for tag in tags:
        tag_ids.append(tag['id'])

    # One query for the whole page: pairs like (tag id, "Django"), each pair once.
    pairs = (
        Bookmark.objects.owned_by(user)
        .filter(tags__in=tag_ids, category__isnull=False)
        .values_list('tags', 'category__name')
        .distinct()
    )

    used_in = {}
    for tag_id, category_name in pairs:
        used_in.setdefault(tag_id, []).append(category_name)

    for tag in tags:
        tag['used_in'] = sorted(used_in.get(tag['id'], []), key=str.lower)


def list_labels(request, model, to_dict):
    form = LabelFilterForm(request.GET)
    if not form.is_valid():
        return form_errors(form)
    filters = form.cleaned_data

    labels = labels_with_counts(model, request.user)
    if filters['q']:
        labels = labels.filter(name__icontains=filters['q'])
    if filters['unused']:
        labels = labels.filter(bookmark_count=0)
    labels = labels.order_by(*LABEL_ORDERS[filters['sort']])

    answer = paginate(request, labels, to_dict, filters['page_size'])
    if model is Tag:
        # The "used in" column of the Tags page.
        add_used_in(answer['results'], request.user)
    return JsonResponse(answer)


def label_list(request, model, form_class, to_dict):
    if request.method == 'GET':
        return list_labels(request, model, to_dict)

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


@allow_methods('DELETE')
def unused_tags(request):
    """Delete all of this user's tags that are on no bookmark."""
    # bookmarks=None: tags without a single bookmark.
    unused = Tag.objects.owned_by(request.user).filter(bookmarks=None)
    # Unused tags have no links to delete with them, so this is the number of tags.
    deleted, _ = unused.delete()
    return JsonResponse({'deleted': deleted})


# The dashboard: numbers about your own collection.


@allow_methods('GET')
def dashboard(request):
    data = dashboard_data(request.user)
    return JsonResponse({
        'totals': data['totals'],
        'recent': [bookmark_to_dict(bookmark) for bookmark in data['recent']],
        'top_categories': [category_info(category) for category in data['top_categories']],
    })


# Public sharing: open to everyone, and only for bookmarks their owners made public.


@login_not_required
@never_cache
@allow_methods('GET')
def public_list(request):
    if too_many_tries(request, 'public', limit=PUBLIC_LIMIT):
        return json_error(TOO_MANY_REQUESTS, 429)

    form = PublicFilterForm(request.GET)
    if not form.is_valid():
        return form_errors(form)
    filters = form.cleaned_data

    bookmarks = filtered_public_bookmarks(filters)
    return JsonResponse(paginate(request, bookmarks, public_bookmark_to_dict, filters['page_size']))


@login_not_required
@never_cache
@allow_methods('GET')
def public_detail(request, pk):
    if too_many_tries(request, 'public', limit=PUBLIC_LIMIT):
        return json_error(TOO_MANY_REQUESTS, 429)

    # A private bookmark gives the same 404 as one that doesn't exist.
    bookmark = public_bookmarks().filter(pk=pk).first()
    if bookmark is None:
        return json_error('Bookmark not found.', 404)
    return JsonResponse(public_bookmark_to_dict(bookmark))
