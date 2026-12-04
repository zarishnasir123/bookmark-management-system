from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from django.db import IntegrityError, transaction
from django.db.models import F

User = get_user_model()
DUPLICATE_USERNAME = 'A user with that username already exists.'


def save_account(form):
    if not form.is_valid():
        return None
    try:
        with transaction.atomic():
            return form.save()
    except IntegrityError:
        # Another request can claim the name after the form validates.
        username = form.cleaned_data['username']
        conflict = User.objects.matching_username(username).exclude(pk=form.instance.pk)
        if not conflict.exists():
            raise
        form.add_error('username', DUPLICATE_USERNAME)
        return None


class RegisterForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ['username', 'email']

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.matching_username(username).exists():
            raise forms.ValidationError(DUPLICATE_USERNAME)
        return username


class MeForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['username', 'email']

    def clean_username(self):
        username = self.cleaned_data['username']
        taken = User.objects.matching_username(username).exclude(pk=self.instance.pk)
        if taken.exists():
            raise forms.ValidationError(DUPLICATE_USERNAME)
        return username

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save(update_fields=self.Meta.fields)
        return user


class AccountPasswordChangeForm(PasswordChangeForm):
    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            # Changing the password expires other sessions and existing API tokens.
            with transaction.atomic():
                user.token_version = F('token_version') + 1
                user.save(update_fields=['password', 'token_version'])
                user.refresh_from_db(fields=['token_version'])
        return user
