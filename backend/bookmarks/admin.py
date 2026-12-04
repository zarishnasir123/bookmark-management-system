from django import forms
from django.contrib import admin
from django.db.models import Count

from .models import Bookmark, Category, Tag


class OwnedLabelAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'bookmark_count', 'created_at']
    list_filter = ['owner']
    search_fields = ['name', 'owner__username']
    list_select_related = ['owner']

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(bookmark_count=Count('bookmarks'))

    def get_readonly_fields(self, request, obj=None):
        return ('owner',) if obj is not None else ()

    @admin.display(description='Bookmarks', ordering='bookmark_count')
    def bookmark_count(self, obj):
        return obj.bookmark_count


@admin.register(Category)
class CategoryAdmin(OwnedLabelAdmin):
    pass


@admin.register(Tag)
class TagAdmin(OwnedLabelAdmin):
    pass


class BookmarkAdminForm(forms.ModelForm):
    class Meta:
        model = Bookmark
        fields = '__all__'

    def clean(self):
        cleaned = super().clean()
        owner = cleaned.get('owner')
        owner_id = owner.pk if owner else self.instance.owner_id
        tags = cleaned.get('tags')
        if owner_id and tags is not None and tags.exclude(owner_id=owner_id).exists():
            self.add_error('tags', 'Choose tags belonging to the bookmark owner.')
        return cleaned


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    form = BookmarkAdminForm
    list_display = ['title', 'owner', 'category', 'is_favorite', 'is_public', 'created_at']
    list_filter = ['is_favorite', 'is_public', 'created_at', 'owner']
    search_fields = ['title', 'url', 'notes', 'owner__username']
    list_select_related = ['owner', 'category']
    autocomplete_fields = ['category', 'tags']
    readonly_fields = ['shared_at', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        return (*fields, 'owner') if obj is not None else fields
