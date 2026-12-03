from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import BlacklistedToken, User

# Show our User model in the admin site.
# UserAdmin is Django's ready-made admin page for users. It already
# handles passwords safely and has search, filters, and permissions.
admin.site.register(User, UserAdmin)


@admin.register(BlacklistedToken)
class BlacklistedTokenAdmin(admin.ModelAdmin):
    list_display = ['jti', 'user', 'blacklisted_at', 'expires_at']
    list_select_related = ['user']
    search_fields = ['user__username']
