from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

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
