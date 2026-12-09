from django.urls import path

from . import views

app_name = 'rentals'

urlpatterns = [
    path('book/<slug:slug>/', views.request_booking_view, name='request_booking'),
    path('my-bookings/', views.my_bookings_view, name='my_bookings'),
    path('booking/<int:pk>/cancel/', views.cancel_booking_view, name='cancel_booking'),
    path('booking/<int:pk>/request-return/', views.request_return_view, name='request_return'),
    path('booking/<int:pk>/review/', views.submit_review_view, name='submit_review'),
    path('owner/requests/', views.owner_rental_requests_view, name='owner_requests'),
    path('owner/booking/<int:pk>/action/', views.owner_booking_action_view, name='owner_booking_action'),
    path('api/estimate/', views.api_calculate_price_view, name='api_estimate'),
]
