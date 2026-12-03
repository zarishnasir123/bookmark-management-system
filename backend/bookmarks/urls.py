"""URLs for the bookmarks app: bookmarks, categories, tags, and public pages."""
from django.urls import path

from . import views

# The namespace for this app. Code uses it like this: reverse('bookmarks:bookmark_list')
app_name = 'bookmarks'

urlpatterns = [
    path('bookmarks/', views.bookmark_list, name='bookmark_list'),
    path('bookmarks/<int:pk>/', views.bookmark_detail, name='bookmark_detail'),
    path('categories/', views.category_list, name='category_list'),
    path('categories/<int:pk>/', views.category_detail, name='category_detail'),
    path('tags/', views.tag_list, name='tag_list'),
    path('tags/<int:pk>/', views.tag_detail, name='tag_detail'),
    path('tags/unused/', views.unused_tags, name='unused_tags'),
]
