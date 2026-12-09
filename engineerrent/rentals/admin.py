from django.contrib import admin

from .models import RentalBooking, Review


@admin.register(RentalBooking)
class RentalBookingAdmin(admin.ModelAdmin):
    list_display = (
        'booking_reference', 'equipment', 'renter', 'owner',
        'start_date', 'end_date', 'quantity', 'total_payable_on_pickup', 'status',
    )
    list_filter = ('status', 'payment_method', 'payment_status')
    search_fields = ('booking_reference', 'equipment__name', 'renter__username', 'owner__username')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('equipment', 'reviewer', 'rating', 'title', 'is_visible', 'created_at')
    list_filter = ('rating', 'is_visible')
    search_fields = ('equipment__name', 'reviewer__username', 'title', 'comment')
