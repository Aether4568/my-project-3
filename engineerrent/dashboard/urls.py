from django.urls import path

from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.redirect_dashboard_view, name='redirect_dashboard'),
    path('student/', views.student_dashboard_view, name='student'),
    path('owner/', views.owner_dashboard_view, name='owner'),
    path('admin/', views.admin_dashboard_view, name='admin_dashboard'),
    path('admin/equipment/<int:pk>/moderate/', views.admin_moderate_equipment_view, name='admin_moderate_equipment'),
    path('admin/user/<int:pk>/suspend/', views.admin_toggle_user_suspension_view, name='admin_toggle_suspension'),
    path('admin/owner/<int:pk>/verify/', views.admin_toggle_owner_verified_view, name='admin_toggle_verified'),
    path('admin/category/add/', views.admin_add_category_view, name='admin_add_category'),
    path('admin/subcategory/add/', views.admin_add_subcategory_view, name='admin_add_subcategory'),
    path('admin/report/<int:pk>/resolve/', views.admin_resolve_report_view, name='admin_resolve_report'),
    path('admin/review/<int:pk>/toggle/', views.admin_toggle_review_visibility_view, name='admin_toggle_review'),
    path('admin/message/<int:pk>/read/', views.admin_mark_contact_read_view, name='admin_mark_contact_read'),
]
