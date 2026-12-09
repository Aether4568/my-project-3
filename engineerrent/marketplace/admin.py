from django.contrib import admin

from .models import (
    EngineeringCategory,
    EngineeringSubcategory,
    Equipment,
    EquipmentImage,
    EquipmentLocation,
    Favourite,
    RentalPricing,
    Report,
)


class EquipmentImageInline(admin.TabularInline):
    model = EquipmentImage
    extra = 1


class EquipmentLocationInline(admin.StackedInline):
    model = EquipmentLocation
    can_delete = False


class RentalPricingInline(admin.StackedInline):
    model = RentalPricing
    can_delete = False


@admin.register(EngineeringCategory)
class EngineeringCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'department_code', 'display_order', 'is_active')
    prepopulated_fields = {'slug': ('name',)}
    list_filter = ('is_active',)
    search_fields = ('name', 'department_code')


@admin.register(EngineeringSubcategory)
class EngineeringSubcategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'group_label', 'display_order', 'is_active')
    list_filter = ('category', 'is_active')
    search_fields = ('name', 'group_label', 'category__name')


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'owner', 'category', 'condition', 'quantity_available',
        'availability_status', 'approval_status', 'is_demo_data', 'created_at',
    )
    list_filter = ('approval_status', 'availability_status', 'condition', 'category', 'is_demo_data')
    search_fields = ('name', 'brand', 'model_number', 'owner__username')
    inlines = [RentalPricingInline, EquipmentLocationInline, EquipmentImageInline]


@admin.register(Favourite)
class FavouriteAdmin(admin.ModelAdmin):
    list_display = ('user', 'equipment', 'created_at')


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ('id', 'equipment', 'reporter', 'reason', 'status', 'created_at')
    list_filter = ('status', 'reason')
    search_fields = ('equipment__name', 'reporter__username', 'details')
