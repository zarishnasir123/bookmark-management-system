from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User

# Show our User model in the admin site.
# UserAdmin is Django's ready-made admin page for users. It already
# handles passwords safely and has search, filters, and permissions.
admin.site.register(User, UserAdmin)
