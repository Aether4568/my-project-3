from django.urls import path

from . import views

app_name = 'marketplace'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('marketplace/', views.marketplace_list_view, name='marketplace_list'),
    path('marketplace/categories/', views.category_list_view, name='category_list'),
    path('marketplace/categories/<slug:slug>/', views.category_detail_view, name='category_detail'),
    path('marketplace/nearby/', views.nearby_equipment_view, name='nearby_equipment'),
    path('marketplace/equipment/<slug:slug>/', views.equipment_detail_view, name='equipment_detail'),
    path('marketplace/equipment/<int:pk>/favourite/', views.toggle_favourite_view, name='toggle_favourite'),
    path('marketplace/equipment/<int:pk>/report/', views.report_equipment_view, name='report_equipment'),
    path('marketplace/favourites/', views.my_favourites_view, name='favourites'),

    # Owner equipment CRUD
    path('marketplace/owner/listings/', views.manage_listings_view, name='manage_listings'),
    path('marketplace/owner/equipment/add/', views.add_equipment_view, name='add_equipment'),
    path('marketplace/owner/equipment/<int:pk>/edit/', views.edit_equipment_view, name='edit_equipment'),
    path(
        'marketplace/owner/equipment/<int:pk>/image/<int:image_id>/delete/',
        views.delete_equipment_image_view,
        name='delete_equipment_image',
    ),
    path(
        'marketplace/owner/equipment/<int:pk>/status/',
        views.toggle_listing_status_view,
        name='toggle_listing_status',
    ),

    # JSON helpers for Vanilla JS
    path('api/subcategories/', views.api_subcategories_view, name='api_subcategories'),
    path('api/locations/', views.api_location_hierarchy_view, name='api_locations'),

    # Informational & support pages
    path('about/', views.about_view, name='about'),
    path('contact/', views.contact_view, name='contact'),
    path('how-it-works/', views.how_it_works_view, name='how_it_works'),
    path('terms/', views.terms_view, name='terms'),
    path('privacy/', views.privacy_view, name='privacy'),
]
