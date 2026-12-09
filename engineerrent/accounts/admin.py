from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import OwnerProfile, User, UserProfile


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'role', 'is_suspended', 'is_staff', 'date_joined')
    list_filter = ('role', 'is_suspended', 'is_staff', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'phone')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('EngineerRent Role & Status', {
            'fields': ('role', 'phone', 'is_suspended', 'suspension_reason'),
        }),
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'college_name', 'department', 'city', 'state', 'pin_code')
    search_fields = ('user__username', 'college_name', 'city', 'pin_code')


@admin.register(OwnerProfile)
class OwnerProfileAdmin(admin.ModelAdmin):
    list_display = (
        'business_or_display_name', 'user', 'owner_type', 'city', 'state', 'is_verified', 'average_rating',
    )
    list_filter = ('owner_type', 'is_verified', 'state')
    search_fields = ('business_or_display_name', 'user__username', 'city', 'pin_code')
