from marketplace.models import EngineeringCategory, Favourite
from notifications.models import Notification


def global_marketplace_context(request):
    """Provide global navigation categories, unread notification count, and favourites count."""
    nav_categories = EngineeringCategory.objects.filter(is_active=True).order_by('display_order', 'name')
    unread_notifications_count = 0
    favourites_count = 0

    if request.user.is_authenticated:
        unread_notifications_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).count()
        favourites_count = Favourite.objects.filter(user=request.user).count()

    return {
        'nav_categories': nav_categories,
        'unread_notifications_count': unread_notifications_count,
        'favourites_count': favourites_count,
    }
