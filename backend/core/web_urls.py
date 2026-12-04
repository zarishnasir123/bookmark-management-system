from django.contrib.auth.views import LogoutView
from django.urls import path

from accounts import web_views as accounts
from bookmarks import web_views as bookmarks
from bookmarks.forms import CategoryForm, TagForm
from bookmarks.models import Category, Tag

from .web_views import home

app_name = 'site'

urlpatterns = [
    path('', home, name='home'),
    path('register/', accounts.register, name='register'),
    path('login/', accounts.SignInView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('logout/confirm/', accounts.confirm_logout, name='logout_confirm'),
    path('account/', accounts.profile, name='profile'),
    path('account/password/', accounts.change_password, name='password_change'),
    path('dashboard/', bookmarks.dashboard, name='dashboard'),
    path('bookmarks/', bookmarks.bookmark_list, name='bookmarks'),
    path('bookmarks/new/', bookmarks.bookmark_form, name='bookmark_create'),
    path('bookmarks/<int:pk>/', bookmarks.bookmark_detail, name='bookmark_detail'),
    path('bookmarks/<int:pk>/edit/', bookmarks.bookmark_form, name='bookmark_edit'),
    path('bookmarks/<int:pk>/delete/', bookmarks.delete_owned, name='bookmark_delete'),
    path('categories/', bookmarks.labels, {'form_class': CategoryForm}, name='categories'),
    path('categories/<int:pk>/edit/', bookmarks.labels, {'form_class': CategoryForm}, name='category_edit'),
    path('categories/<int:pk>/delete/', bookmarks.delete_owned, {'model': Category}, name='category_delete'),
    path('tags/', bookmarks.labels, {'form_class': TagForm}, name='tags'),
    path('tags/<int:pk>/edit/', bookmarks.labels, {'form_class': TagForm}, name='tag_edit'),
    path('tags/<int:pk>/delete/', bookmarks.delete_owned, {'model': Tag}, name='tag_delete'),
    path('explore/', bookmarks.public_list, name='explore'),
    path('explore/<int:pk>/', bookmarks.public_detail, name='public_detail'),
]
