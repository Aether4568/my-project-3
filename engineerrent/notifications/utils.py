from .models import Notification


def notify_user(recipient, title, message, notification_type=Notification.TYPE_SYSTEM, link_url=''):
    """Create an in-app notification safely."""
    if not recipient:
        return None
    return Notification.objects.create(
        recipient=recipient,
        title=title[:180],
        message=message,
        notification_type=notification_type,
        link_url=link_url[:255],
    )
