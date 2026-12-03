from django import forms

from .models import Bookmark, Category


class BookmarkForm(forms.ModelForm):
    class Meta:
        model = Bookmark
        fields = ['title', 'url', 'notes', 'category', 'is_favorite']

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Only offer this user's own categories. Any other id is refused.
        self.fields['category'].queryset = Category.objects.owned_by(user)
