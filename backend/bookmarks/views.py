from django.http import HttpResponse, JsonResponse

from core.api import allow_methods, bad_json, form_errors, json_error, paginate, read_json

from .forms import BookmarkForm
from .models import Bookmark
from .serializers import bookmark_to_dict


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
