from django.contrib import admin

from .models import ContactMessage, Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'title', 'notification_type', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read')
    search_fields = ('recipient__username', 'title', 'message')


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'message_type', 'name', 'email', 'is_read', 'created_at')
    list_filter = ('message_type', 'is_read')
    search_fields = ('subject', 'name', 'email', 'message')
