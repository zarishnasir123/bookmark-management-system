from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from django.db import transaction
from django.db.models import F

User = get_user_model()


class RegisterForm(UserCreationForm):
    # UserCreationForm already checks password1 and password2,
    # Django's password rules, and taken usernames in any case.
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ['username', 'email']


class MeForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['username', 'email']

    def clean_username(self):
        username = self.cleaned_data['username']
        taken = User.objects.filter(username__iexact=username).exclude(pk=self.instance.pk)
        if taken.exists():
            raise forms.ValidationError('A user with that username already exists.')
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
