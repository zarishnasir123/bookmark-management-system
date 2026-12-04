from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from django.db import IntegrityError, transaction
from django.db.models import F

from .emails import DUPLICATE_EMAIL

User = get_user_model()
DUPLICATE_USERNAME = 'A user with that username already exists.'


def save_account(form):
    if not form.is_valid():
        return None
    try:
        with transaction.atomic():
            return form.save()
    except IntegrityError:
        # Another request can claim an identifier after the form validates.
        username = form.cleaned_data['username']
        email = form.cleaned_data['email']
        username_taken = User.objects.matching_username(username).exclude(pk=form.instance.pk).exists()
        email_taken = email and User.objects.matching_email(email).exclude(pk=form.instance.pk).exists()
        if not (username_taken or email_taken):
            raise
        if username_taken:
            form.add_error('username', DUPLICATE_USERNAME)
        if email_taken:
            form.add_error('email', DUPLICATE_EMAIL)
        return None


class UniqueEmailMixin:
    def clean_email(self):
        email = self.cleaned_data['email']
        if email and User.objects.matching_email(email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(DUPLICATE_EMAIL)
        return email


class RegisterForm(UniqueEmailMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ['username', 'email']

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.matching_username(username).exists():
            raise forms.ValidationError(DUPLICATE_USERNAME)
        return username


class MeForm(UniqueEmailMixin, forms.ModelForm):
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
