from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@never_cache
@require_safe
def home(request):
    if request.user.is_authenticated:
        return redirect('site:dashboard')
    return render(request, 'core/home.html')
