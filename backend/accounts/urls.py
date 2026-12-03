"""URLs for the accounts app: register, log in, tokens, and your account."""
from django.urls import path

from . import views

# The namespace for this app. Code uses it like this: reverse('accounts:login')
app_name = 'accounts'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.login, name='login'),
    path('refresh/', views.refresh, name='refresh'),
    path('logout/', views.logout, name='logout'),
    path('me/', views.me, name='me'),
    path('password/change/', views.change_password, name='password_change'),
]
