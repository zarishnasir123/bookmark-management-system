"""
The main URL list for the whole site.

Each app keeps its own URLs in its own urls.py file.
This file only connects those files to the site.
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    # The JSON API
    path('api/', include('core.urls')),
    path('api/auth/', include('accounts.urls')),
    path('api/', include('bookmarks.urls')),
]

# Answer errors with JSON instead of HTML pages.
handler404 = 'core.views.not_found'
handler500 = 'core.views.server_error'
