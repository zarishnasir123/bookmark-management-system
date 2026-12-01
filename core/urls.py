"""URLs for the core app: the home page."""
from django.urls import path

from . import views

# The namespace for this app. Links use it like this: {% url 'core:home' %}
app_name = 'core'

urlpatterns = [
    path('', views.HomeView.as_view(), name='home'),
]
