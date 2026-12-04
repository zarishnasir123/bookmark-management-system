from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from core.ratelimit import too_many_tries

from .forms import DUPLICATE_NAME, BrowserBookmarkFilterForm, BrowserBookmarkForm, PublicFilterForm
from .models import Bookmark
from .services import (
    PUBLIC_LIMIT,
    TOO_MANY_REQUESTS,
    dashboard_data,
    filtered_bookmarks,
    filtered_public_bookmarks,
    labels_with_counts,
    public_bookmarks,
    save_bookmark,
    save_label,
)

BOOKMARKS_PER_PAGE = 6


@login_required
@never_cache
@require_safe
def dashboard(request):
    return render(request, 'core/home_user.html', dashboard_data(request.user))


@login_required
@never_cache
@require_safe
def bookmark_list(request):
    form = BrowserBookmarkFilterForm(request.GET, user=request.user)
    valid = form.is_valid()
    items = filtered_bookmarks(request.user, form.cleaned_data) if valid else Bookmark.objects.none()
    page = Paginator(items, BOOKMARKS_PER_PAGE).get_page(request.GET.get('page'))
    return render(request, 'core/bookmark_list.html', {'form': form, 'page_obj': page},
                  status=200 if valid else 400)


@login_required
@never_cache
@require_safe
def bookmark_detail(request, pk):
    bookmarks = Bookmark.objects.owned_by(request.user).with_relations()
    bookmark = get_object_or_404(bookmarks, pk=pk)
    return render(request, 'core/bookmark_detail.html', {'bookmark': bookmark})


@login_required
@never_cache
@require_http_methods(['GET', 'POST', 'HEAD'])
def bookmark_form(request, pk=None):
    bookmark = Bookmark(owner=request.user)
    if pk is not None:
        bookmark = get_object_or_404(Bookmark.objects.owned_by(request.user), pk=pk)
    form = BrowserBookmarkForm(
        request.POST if request.method == 'POST' else None, instance=bookmark, user=request.user,
    )
    if request.method == 'POST' and form.is_valid():
        bookmark = save_bookmark(form, request.user)
        messages.success(request, 'Bookmark saved.')
        return redirect('site:bookmark_detail', pk=bookmark.pk)
    return render(request, 'core/bookmark_form.html', {'form': form, 'bookmark': bookmark})


@login_required
@never_cache
@require_http_methods(['GET', 'POST', 'HEAD'])
def labels(request, form_class, pk=None):
    model = form_class.Meta.model
    items = labels_with_counts(model, request.user)
    label = model(owner=request.user) if pk is None else get_object_or_404(items, pk=pk)
    form = form_class(request.POST if request.method == 'POST' else None, instance=label,
                      user=request.user)
    plural_name = model._meta.verbose_name_plural
    if request.method == 'POST' and form.is_valid():
        if save_label(form.save(commit=False)):
            messages.success(request, f'{model._meta.verbose_name.capitalize()} saved.')
            return redirect(f'site:{plural_name}')
        form.add_error('name', DUPLICATE_NAME)

    return render(request, 'core/labels.html', {
        'form': form, 'label': label, 'items': items, 'kind': model._meta.verbose_name,
        'heading': plural_name.capitalize(), 'list_url': reverse(f'site:{plural_name}'),
        'edit_view': f'site:{model._meta.model_name}_edit',
        'delete_view': f'site:{model._meta.model_name}_delete',
    })


@login_required
@never_cache
@require_http_methods(['GET', 'POST', 'HEAD'])
def delete_owned(request, pk, model=Bookmark):
    item = get_object_or_404(model.objects.owned_by(request.user), pk=pk)
    kind = model._meta.verbose_name
    list_url = reverse(f'site:{model._meta.verbose_name_plural}')
    if request.method == 'POST' and request.POST.get('confirm') == 'yes':
        item.delete()
        messages.success(request, f'{kind.capitalize()} deleted.')
        return redirect(list_url)
    cancel_url = reverse('site:bookmark_detail', args=[pk]) if model is Bookmark else list_url
    return render(request, 'core/confirm_delete.html', {
        'item': item, 'kind': kind, 'cancel_url': cancel_url,
    }, status=400 if request.method == 'POST' else 200)


@never_cache
@require_safe
def public_list(request):
    if too_many_tries(request, 'public', limit=PUBLIC_LIMIT):
        return render(request, 'core/rate_limited.html', {'error': TOO_MANY_REQUESTS}, status=429)
    form = PublicFilterForm(request.GET)
    valid = form.is_valid()
    items = filtered_public_bookmarks(form.cleaned_data) if valid else Bookmark.objects.none()
    page = Paginator(items, BOOKMARKS_PER_PAGE).get_page(request.GET.get('page'))
    return render(request, 'core/public_list.html', {'form': form, 'page_obj': page},
                  status=200 if valid else 400)


@never_cache
@require_safe
def public_detail(request, pk):
    if too_many_tries(request, 'public', limit=PUBLIC_LIMIT):
        return render(request, 'core/rate_limited.html', {'error': TOO_MANY_REQUESTS}, status=429)
    bookmark = get_object_or_404(public_bookmarks(), pk=pk)
    return render(request, 'core/public_detail.html', {'bookmark': bookmark})
