from django.conf import settings
from django.db import models

from marketplace.models import Equipment


class Notification(models.Model):
    """In-app notification for booking updates, listing approvals, reviews, and messages."""

    TYPE_BOOKING = 'booking'
    TYPE_APPROVAL = 'approval'
    TYPE_MESSAGE = 'message'
    TYPE_REVIEW = 'review'
    TYPE_REPORT = 'report'
    TYPE_SYSTEM = 'system'

    TYPE_CHOICES = [
        (TYPE_BOOKING, 'Booking Update'),
        (TYPE_APPROVAL, 'Listing Approval'),
        (TYPE_MESSAGE, 'Direct Inquiry'),
        (TYPE_REVIEW, 'Review Received'),
        (TYPE_REPORT, 'Report Update'),
        (TYPE_SYSTEM, 'System Notice'),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    title = models.CharField(max_length=180)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default=TYPE_SYSTEM,
        db_index=True,
    )
    link_url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read', '-created_at']),
        ]

    def __str__(self):
        return f"Notification for {self.recipient.username}: {self.title}"


class ContactMessage(models.Model):
    """Contact Us messages and Student-to-Owner equipment inquiries."""

    TYPE_GENERAL = 'general_contact'
    TYPE_OWNER_INQUIRY = 'owner_inquiry'

    MESSAGE_TYPE_CHOICES = [
        (TYPE_GENERAL, 'General Contact / Support'),
        (TYPE_OWNER_INQUIRY, 'Equipment Inquiry to Owner'),
    ]

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_contact_messages',
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='received_inquiries',
    )
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='inquiries',
    )
    message_type = models.CharField(
        max_length=25,
        choices=MESSAGE_TYPE_CHOICES,
        default=TYPE_GENERAL,
        db_index=True,
    )
    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.get_message_type_display()}] {self.subject} ({self.email})"
