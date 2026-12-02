"""URLs for the core app: shared API endpoints."""
from django.urls import path

from . import views

# The namespace for this app. Code uses it like this: reverse('core:health')
app_name = 'core'

urlpatterns = [
    path('health/', views.health, name='health'),
]
