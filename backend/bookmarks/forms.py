from django import forms

from core.api import MAX_PAGE_SIZE, PAGE_SIZE

from .models import LABEL_NAME_LENGTH, NOTES_MAX_LENGTH, Bookmark, Category, Tag

DUPLICATE_NAME = 'You already have one with this name.'
MAX_TAGS = 10


class TagNamesField(forms.Field):
    """Tag names sent as a JSON list, like ["django", "login"]."""

    def to_python(self, value):
        """Turn the JSON value into a clean list of names."""
        if value is None:
            return []
        if not isinstance(value, list):
            raise forms.ValidationError('Send the tags as a list, like ["django", "login"].')

        names = []
        seen = set()
        for item in value:
            if not isinstance(item, str):
                raise forms.ValidationError('Each tag must be text.')
            name = item.strip()
            # Skip empty names, and names already in the list in any case.
            if name == '' or name.lower() in seen:
                continue
            seen.add(name.lower())
            names.append(name)
        return names

    def validate(self, names):
        """Check the rules on the clean list."""
        super().validate(names)
        if len(names) > MAX_TAGS:
            raise forms.ValidationError(f'A bookmark can have at most {MAX_TAGS} tags.')
        for name in names:
            if len(name) > LABEL_NAME_LENGTH:
                raise forms.ValidationError(
                    f'Each tag can have at most {LABEL_NAME_LENGTH} characters.'
                )


class JsonBooleanField(forms.BooleanField):
    """Only JSON true or false. Anything else, like "0" or "no", is refused."""

    # TextInput hands over the value as it is. The normal checkbox would turn "0" into True.
    widget = forms.TextInput

    def to_python(self, value):
        if value is None:
            return False
        if value is True or value is False:
            return value
        raise forms.ValidationError('Send true or false.')


class BookmarkForm(forms.ModelForm):
    # Our own field: the model's tags field would want tag ids, but we take names.
    tags = TagNamesField(required=False)
    # Every text needs an upper limit, or one request could save megabytes.
    notes = forms.CharField(required=False, max_length=NOTES_MAX_LENGTH)

    class Meta:
        model = Bookmark
        fields = ['title', 'url', 'notes', 'category', 'is_favorite', 'is_public']
        # is_public decides who can read the notes, so it must never be a guess.
        field_classes = {'is_favorite': JsonBooleanField, 'is_public': JsonBooleanField}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Only offer this user's own categories. Any other id is refused.
        self.fields['category'].queryset = Category.objects.owned_by(user)


class BrowserBookmarkForm(BookmarkForm):
    notes = forms.CharField(required=False, max_length=NOTES_MAX_LENGTH, widget=forms.Textarea)
    tags = forms.ModelMultipleChoiceField(
        queryset=Tag.objects.none(), required=False, widget=forms.CheckboxSelectMultiple,
    )

    class Meta(BookmarkForm.Meta):
        fields = [*BookmarkForm.Meta.fields, 'tags']
        field_classes = {}
        help_texts = {'is_public': 'Anyone can see the title, link, notes, and your username.'}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        self.fields['tags'].queryset = Tag.objects.owned_by(user)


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


class ListFilterForm(forms.Form):
    """Checks what every list reads from the address: ?q= and ?page_size=."""

    q = forms.CharField(required=False, max_length=100)
    page_size = forms.IntegerField(required=False, min_value=1, max_value=MAX_PAGE_SIZE)

    def clean_page_size(self):
        # Nothing sent: the normal page size.
        return self.cleaned_data['page_size'] or PAGE_SIZE


class BookmarkFilterForm(ListFilterForm):
    SORTS = [
        ('newest', 'Newest first'), ('oldest', 'Oldest first'),
        ('updated', 'Recently updated'), ('title', 'Title A to Z'),
    ]
    VISIBILITIES = [('all', 'All'), ('private', 'Private'), ('public', 'Public')]

    category = forms.ModelChoiceField(
        queryset=Category.objects.none(), required=False, empty_label='All categories',
    )
    tag = forms.CharField(required=False, max_length=LABEL_NAME_LENGTH)
    # empty_value: the choice to use when the address has none.
    sort = forms.TypedChoiceField(choices=SORTS, required=False, empty_value='newest')
    visibility = forms.TypedChoiceField(choices=VISIBILITIES, required=False, empty_value='all')

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Only this user's own categories. Any other id answers 400.
        self.fields['category'].queryset = Category.objects.owned_by(user)


class LabelFilterForm(ListFilterForm):
    SORTS = [('name', 'Name A to Z'), ('most_used', 'Most used first'), ('newest', 'Newest first')]

    sort = forms.TypedChoiceField(choices=SORTS, required=False, empty_value='name')
    # TextInput hands over the text as it is, so "0" and "false" both mean no.
    unused = forms.BooleanField(required=False, widget=forms.TextInput)


class PublicFilterForm(ListFilterForm):
    SORTS = [('newest', 'Recently shared'), ('oldest', 'Shared longest ago'), ('title', 'Title A to Z')]

    sort = forms.TypedChoiceField(choices=SORTS, required=False, empty_value='newest')


class BrowserBookmarkFilterForm(BookmarkFilterForm):
    q = forms.CharField(label='Search', required=False, max_length=100)
    tag = forms.ChoiceField(required=False)

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        names = Tag.objects.owned_by(user).values_list('name', flat=True)
        self.fields['tag'].choices = [('', 'All tags'), *((name, name) for name in names)]
