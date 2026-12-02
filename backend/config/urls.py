"""
The main URL list for the whole site.

Each app keeps its own URLs in its own urls.py file.
This file only connects those files to the site.
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    # Version 1 of the API
    path('api/v1/', include('core.urls')),
    path('api/v1/auth/', include('accounts.urls')),
    path('api/v1/', include('bookmarks.urls')),
]

# Answer errors with JSON instead of HTML pages.
handler404 = 'core.views.not_found'
handler500 = 'core.views.server_error'
