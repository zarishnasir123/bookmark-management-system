from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from core.ratelimit import too_many_tries

from .forms import AccountPasswordChangeForm, MeForm, RegisterForm, save_account

TOO_MANY_TRIES = 'Too many tries. Wait a minute and try again.'


class SignInView(LoginView):
    template_name = 'core/auth.html'
    redirect_authenticated_user = True
    extra_context = {'heading': 'Log in', 'submit_label': 'Log in'}

    def post(self, request, *args, **kwargs):
        if too_many_tries(request, 'login'):
            form = self.get_form_class()(request)
            context = self.get_context_data(form=form, rate_limit_error=TOO_MANY_TRIES)
            return self.render_to_response(context, status=429)
        return super().post(request, *args, **kwargs)


@login_required
@never_cache
@require_safe
def confirm_logout(request):
    return render(request, 'core/confirm_logout.html')


@never_cache
@require_http_methods(['GET', 'POST', 'HEAD'])
def register(request):
    if request.user.is_authenticated:
        return redirect('site:dashboard')
    context = {'heading': 'Create account', 'submit_label': 'Create account'}
    if request.method == 'POST' and too_many_tries(request, 'register'):
        context.update(form=RegisterForm(), rate_limit_error=TOO_MANY_TRIES)
        return render(request, 'core/auth.html', context, status=429)

    form = RegisterForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and save_account(form) is not None:
        messages.success(request, 'Account created. Log in to open your collection.')
        return redirect('site:login')
    return render(request, 'core/auth.html', {**context, 'form': form})


@login_required
@never_cache
@require_http_methods(['GET', 'POST', 'HEAD'])
def profile(request):
    form = MeForm(request.POST if request.method == 'POST' else None, instance=request.user)
    if request.method == 'POST' and save_account(form) is not None:
        messages.success(request, 'Account settings saved.')
        return redirect('site:profile')
    return render(request, 'core/account_form.html', {
        'form': form, 'heading': 'Account settings', 'submit_label': 'Save settings',
    })


@login_required
@never_cache
@require_http_methods(['GET', 'POST', 'HEAD'])
def change_password(request):
    context = {'heading': 'Change password', 'submit_label': 'Change password'}
    if request.method == 'POST' and too_many_tries(request, 'password'):
        context.update(form=AccountPasswordChangeForm(request.user), rate_limit_error=TOO_MANY_TRIES)
        return render(request, 'core/account_form.html', context, status=429)

    form = AccountPasswordChangeForm(request.user, request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, 'Password changed.')
        return redirect('site:profile')
    return render(request, 'core/account_form.html', {**context, 'form': form})
