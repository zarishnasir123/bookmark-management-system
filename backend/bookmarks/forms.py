from django import forms

from .models import Bookmark, Category, Tag

DUPLICATE_NAME = 'You already have one with this name.'


class BookmarkForm(forms.ModelForm):
    class Meta:
        model = Bookmark
        fields = ['title', 'url', 'notes', 'category', 'is_favorite']

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Only offer this user's own categories. Any other id is refused.
        self.fields['category'].queryset = Category.objects.owned_by(user)


class OwnedLabelForm(forms.ModelForm):
    """Shared form for Category and Tag: the name must be new for this user."""

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = self.cleaned_data['name']
        # iexact: "django" and "Django" count as the same name.
        # exclude(): when renaming, the label may keep its own name.
        mine = self._meta.model.objects.owned_by(self.user)
        if mine.filter(name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(DUPLICATE_NAME)
        return name


class CategoryForm(OwnedLabelForm):
    class Meta:
        model = Category
        fields = ['name']


class TagForm(OwnedLabelForm):
    class Meta:
        model = Tag
        fields = ['name']
