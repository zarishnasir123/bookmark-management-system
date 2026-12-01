"""
The main URL list for the whole site.

Each app keeps its own URLs in its own urls.py file.
This file only connects those files to the site.
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('', include('core.urls')),
    path('', include('bookmarks.urls')),
]
