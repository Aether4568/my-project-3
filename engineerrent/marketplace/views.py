import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.decorators import owner_required
from accounts.models import OwnerProfile, User
from notifications.models import ContactMessage, Notification
from notifications.utils import notify_user
from rentals.models import RentalBooking, Review

from .forms import (
    ContactUsForm,
    EquipmentForm,
    EquipmentLocationForm,
    EquipmentReportForm,
    OwnerInquiryForm,
    RentalPricingForm,
    validate_multiple_equipment_images,
)
from .location_data import LOCATION_HIERARCHY
from .models import (
    EngineeringCategory,
    EngineeringSubcategory,
    Equipment,
    EquipmentImage,
    EquipmentLocation,
    Favourite,
    RentalPricing,
)
from .services import filter_and_sort_equipment


def _favourite_ids_for_user(user):
    if not user.is_authenticated:
        return set()
    return set(Favourite.objects.filter(user=user).values_list('equipment_id', flat=True))


def home_view(request):
    categories = (
        EngineeringCategory.objects.filter(is_active=True)
        .annotate(
            listing_count=Count(
                'equipments',
                filter=Q(equipments__approval_status=Equipment.APPROVAL_APPROVED),
            )
        )
        .order_by('display_order', 'name')
    )

    approved_qs = (
        Equipment.objects.filter(
            approval_status=Equipment.APPROVAL_APPROVED,
            owner__is_suspended=False,
        )
        .select_related('owner', 'owner__owner_profile', 'category', 'subcategory', 'pricing', 'location')
        .prefetch_related('images')
    )

    popular_equipment = list(
        approved_qs.order_by('-average_rating', '-views_count', '-created_at')[:8]
    )

    # Nearby preview using user's profile city/state or latest approved listings
    nearby_qs = approved_qs
    selected_city = request.GET.get('city', '').strip()
    if not selected_city and request.user.is_authenticated and hasattr(request.user, 'user_profile'):
        selected_city = request.user.user_profile.city or ''
    if selected_city:
        city_matches = list(nearby_qs.filter(location__city__icontains=selected_city)[:4])
        nearby_equipment = city_matches if city_matches else list(nearby_qs.order_by('-created_at')[:4])
    else:
        nearby_equipment = list(nearby_qs.order_by('-created_at')[:4])

    cities = (
        EquipmentLocation.objects.filter(equipment__approval_status=Equipment.APPROVAL_APPROVED)
        .values_list('city', flat=True)
        .distinct()
        .order_by('city')
    )

    stats = {
        'equipment_count': approved_qs.count(),
        'owner_count': OwnerProfile.objects.filter(user__is_suspended=False).count(),
        'city_count': cities.count(),
        'completed_rentals': RentalBooking.objects.filter(status=RentalBooking.STATUS_COMPLETED).count(),
    }

    return render(request, 'home.html', {
        'categories': categories,
        'popular_equipment': popular_equipment,
        'nearby_equipment': nearby_equipment,
        'selected_city': selected_city,
        'available_cities': list(cities),
        'stats': stats,
        'favourite_ids': _favourite_ids_for_user(request.user),
    })


def marketplace_list_view(request):
    result = filter_and_sort_equipment(request)
    paginator = Paginator(result['equipments'], 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    categories = EngineeringCategory.objects.filter(is_active=True)
    subcategories = EngineeringSubcategory.objects.filter(is_active=True)
    if result['filters']['category']:
        subcategories = subcategories.filter(category__slug=result['filters']['category'])

    return render(request, 'marketplace/marketplace_list.html', {
        'page_obj': page_obj,
        'total_results': len(result['equipments']),
        'filters': result['filters'],
        'ref_lat': result['ref_lat'],
        'ref_lng': result['ref_lng'],
        'ref_label': result['ref_label'],
        'categories': categories,
        'subcategories': subcategories,
        'condition_choices': Equipment.CONDITION_CHOICES,
        'availability_choices': Equipment.AVAILABILITY_CHOICES,
        'location_hierarchy': LOCATION_HIERARCHY,
        'favourite_ids': _favourite_ids_for_user(request.user),
    })


def category_list_view(request):
    categories = (
        EngineeringCategory.objects.filter(is_active=True)
        .prefetch_related('subcategories')
        .annotate(
            listing_count=Count(
                'equipments',
                filter=Q(equipments__approval_status=Equipment.APPROVAL_APPROVED),
            )
        )
        .order_by('display_order', 'name')
    )
    return render(request, 'marketplace/category_list.html', {
        'categories': categories,
    })


def category_detail_view(request, slug):
    category = get_object_or_404(EngineeringCategory, slug=slug, is_active=True)
    result = filter_and_sort_equipment(request, forced_category=category)
    paginator = Paginator(result['equipments'], 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    subcategories = (
        category.subcategories.filter(is_active=True)
        .annotate(
            listing_count=Count(
                'equipments',
                filter=Q(equipments__approval_status=Equipment.APPROVAL_APPROVED),
            )
        )
        .order_by('display_order', 'group_label', 'name')
    )

    return render(request, 'marketplace/category_detail.html', {
        'category': category,
        'subcategories': subcategories,
        'page_obj': page_obj,
        'total_results': len(result['equipments']),
        'filters': result['filters'],
        'ref_label': result['ref_label'],
        'favourite_ids': _favourite_ids_for_user(request.user),
    })


def nearby_equipment_view(request):
    result = filter_and_sort_equipment(request)
    equipments = result['equipments']

    # Build safe map markers (public pickup area only, never private home address)
    map_markers = []
    for eq in equipments:
        loc = getattr(eq, 'location', None)
        pricing = getattr(eq, 'pricing', None)
        if loc and loc.latitude is not None and loc.longitude is not None:
            owner_name = eq.owner.display_name
            map_markers.append({
                'id': eq.id,
                'name': eq.name,
                'url': reverse('marketplace:equipment_detail', kwargs={'slug': eq.slug}),
                'lat': float(loc.latitude),
                'lng': float(loc.longitude),
                'pickup': loc.public_pickup_location,
                'city': loc.short_location,
                'daily_price': str(pricing.daily_price) if pricing else '0',
                'distance_km': eq.distance_km,
                'owner': owner_name,
                'status': eq.get_availability_status_display(),
            })

    paginator = Paginator(equipments, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'marketplace/nearby.html', {
        'page_obj': page_obj,
        'total_results': len(equipments),
        'filters': result['filters'],
        'ref_lat': result['ref_lat'],
        'ref_lng': result['ref_lng'],
        'ref_label': result['ref_label'],
        'map_markers_json': json.dumps(map_markers),
        'location_hierarchy': LOCATION_HIERARCHY,
        'categories': EngineeringCategory.objects.filter(is_active=True),
        'favourite_ids': _favourite_ids_for_user(request.user),
    })


def equipment_detail_view(request, slug):
    equipment = get_object_or_404(
        Equipment.objects.select_related(
            'owner', 'owner__owner_profile', 'category', 'subcategory', 'pricing', 'location'
        ).prefetch_related('images'),
        slug=slug,
    )

    is_owner_or_admin = (
        request.user.is_authenticated
        and (request.user == equipment.owner or request.user.is_platform_admin)
    )
    if equipment.approval_status != Equipment.APPROVAL_APPROVED and not is_owner_or_admin:
        messages.warning(request, 'This equipment listing is pending approval or unavailable.')
        return redirect('marketplace:marketplace_list')

    Equipment.objects.filter(pk=equipment.pk).update(views_count=F('views_count') + 1)

    reviews = (
        Review.objects.filter(equipment=equipment, is_visible=True)
        .select_related('reviewer')
        .order_by('-created_at')
    )
    is_favourited = (
        request.user.is_authenticated
        and Favourite.objects.filter(user=request.user, equipment=equipment).exists()
    )

    related_equipments = (
        Equipment.objects.filter(
            category=equipment.category,
            approval_status=Equipment.APPROVAL_APPROVED,
            owner__is_suspended=False,
        )
        .exclude(pk=equipment.pk)
        .select_related('pricing', 'location', 'owner__owner_profile')
        .prefetch_related('images')[:4]
    )

    inquiry_initial = {'subject': f"Inquiry about {equipment.name}"}
    if request.user.is_authenticated:
        inquiry_initial.update({
            'name': request.user.get_full_name() or request.user.username,
            'email': request.user.email,
            'phone': request.user.phone,
        })

    inquiry_form = OwnerInquiryForm(initial=inquiry_initial)
    report_form = EquipmentReportForm()

    # Handle Contact Owner inquiry submission
    if request.method == 'POST' and request.POST.get('form_type') == 'owner_inquiry':
        if not request.user.is_authenticated:
            messages.warning(request, 'Please log in to contact the equipment owner.')
            return redirect(f"{reverse('accounts:login')}?next={request.path}")
        inquiry_form = OwnerInquiryForm(request.POST)
        if inquiry_form.is_valid():
            msg = inquiry_form.save(commit=False)
            msg.sender = request.user
            msg.recipient = equipment.owner
            msg.equipment = equipment
            msg.message_type = ContactMessage.TYPE_OWNER_INQUIRY
            msg.save()
            notify_user(
                recipient=equipment.owner,
                title=f"New inquiry for {equipment.name}",
                message=f"{msg.name} ({msg.email}) wrote: {msg.message[:180]}",
                notification_type=Notification.TYPE_MESSAGE,
                link_url=reverse('dashboard:owner'),
            )
            messages.success(request, 'Your inquiry has been sent to the equipment owner.')
            return redirect('marketplace:equipment_detail', slug=equipment.slug)
        messages.error(request, 'Please check the inquiry form fields.')

    return render(request, 'marketplace/equipment_detail.html', {
        'equipment': equipment,
        'reviews': reviews,
        'is_favourited': is_favourited,
        'related_equipments': related_equipments,
        'inquiry_form': inquiry_form,
        'report_form': report_form,
        'is_owner_or_admin': is_owner_or_admin,
    })


@login_required
@require_POST
def report_equipment_view(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    form = EquipmentReportForm(request.POST)
    if form.is_valid():
        report = form.save(commit=False)
        report.reporter = request.user
        report.equipment = equipment
        report.reported_user = equipment.owner
        report.save()

        admins = User.objects.filter(Q(role=User.ROLE_ADMIN) | Q(is_superuser=True))
        for admin_user in admins:
            notify_user(
                recipient=admin_user,
                title=f"Listing reported: {equipment.name}",
                message=f"Reported by {request.user.username} for '{report.get_reason_display()}'.",
                notification_type=Notification.TYPE_REPORT,
                link_url=reverse('dashboard:admin_dashboard'),
            )
        messages.success(request, 'Thank you. Your report has been submitted to the moderation team.')
    else:
        messages.error(request, 'Please provide valid report details.')
    return redirect('marketplace:equipment_detail', slug=equipment.slug)


@login_required
@require_POST
def toggle_favourite_view(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    fav, created = Favourite.objects.get_or_create(user=request.user, equipment=equipment)
    if not created:
        fav.delete()
        is_fav = False
        msg = f"Removed {equipment.name} from favourites."
    else:
        is_fav = True
        msg = f"Saved {equipment.name} to favourites."

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        count = Favourite.objects.filter(user=request.user).count()
        return JsonResponse({'is_favourited': is_fav, 'favourites_count': count, 'message': msg})

    messages.success(request, msg)
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or reverse('marketplace:favourites')
    return redirect(next_url)


@login_required
def my_favourites_view(request):
    favourites = (
        Favourite.objects.filter(user=request.user)
        .select_related(
            'equipment', 'equipment__category', 'equipment__pricing',
            'equipment__location', 'equipment__owner__owner_profile',
        )
        .prefetch_related('equipment__images')
    )
    return render(request, 'marketplace/favourites.html', {
        'favourites': favourites,
    })


@owner_required
def add_equipment_view(request):
    owner_profile = getattr(request.user, 'owner_profile', None)
    initial_loc = {}
    if owner_profile:
        initial_loc = {
            'state': owner_profile.state,
            'district': owner_profile.district,
            'city': owner_profile.city,
            'locality': owner_profile.locality,
            'pin_code': owner_profile.pin_code,
            'public_pickup_location': owner_profile.public_pickup_location,
            'latitude': owner_profile.latitude,
            'longitude': owner_profile.longitude,
        }

    if request.method == 'POST':
        eq_form = EquipmentForm(request.POST)
        pricing_form = RentalPricingForm(request.POST, prefix='pricing')
        loc_form = EquipmentLocationForm(request.POST, prefix='loc')
        uploaded_images = request.FILES.getlist('images')

        image_error = None
        if not uploaded_images:
            image_error = 'Please upload at least one photograph of the equipment.'
        else:
            try:
                validate_multiple_equipment_images(uploaded_images)
            except ValidationError as exc:
                image_error = exc.message

        if eq_form.is_valid() and pricing_form.is_valid() and loc_form.is_valid() and not image_error:
            with transaction.atomic():
                equipment = eq_form.save(commit=False)
                equipment.owner = request.user
                equipment.quantity_available = equipment.quantity_total
                equipment.approval_status = (
                    Equipment.APPROVAL_APPROVED
                    if request.user.is_platform_admin
                    else Equipment.APPROVAL_PENDING
                )
                equipment.save()

                pricing = pricing_form.save(commit=False)
                pricing.equipment = equipment
                pricing.save()

                loc = loc_form.save(commit=False)
                loc.equipment = equipment
                loc.save()

                for idx, img_file in enumerate(uploaded_images):
                    EquipmentImage.objects.create(
                        equipment=equipment,
                        image=img_file,
                        alt_text=f"{equipment.name} photo {idx + 1}",
                        is_primary=(idx == 0),
                        display_order=idx,
                    )

            if equipment.approval_status == Equipment.APPROVAL_PENDING:
                admins = User.objects.filter(Q(role=User.ROLE_ADMIN) | Q(is_superuser=True))
                for admin_user in admins:
                    notify_user(
                        recipient=admin_user,
                        title=f"New equipment listing awaiting approval: {equipment.name}",
                        message=f"{request.user.display_name} submitted '{equipment.name}' in {equipment.category.name}.",
                        notification_type=Notification.TYPE_APPROVAL,
                        link_url=reverse('dashboard:admin_dashboard'),
                    )
                messages.success(
                    request,
                    f"'{equipment.name}' was submitted and is pending administrator approval.",
                )
            else:
                messages.success(request, f"'{equipment.name}' is now live on the marketplace!")
            return redirect('marketplace:manage_listings')

        if image_error:
            messages.error(request, image_error)
        else:
            messages.error(request, 'Please correct the errors in the equipment form.')
    else:
        eq_form = EquipmentForm()
        pricing_form = RentalPricingForm(prefix='pricing', initial={'minimum_rental_days': 1, 'security_deposit': 0})
        loc_form = EquipmentLocationForm(prefix='loc', initial=initial_loc)

    return render(request, 'marketplace/equipment_form.html', {
        'mode': 'add',
        'eq_form': eq_form,
        'pricing_form': pricing_form,
        'loc_form': loc_form,
        'location_hierarchy': LOCATION_HIERARCHY,
    })


@owner_required
def edit_equipment_view(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    if equipment.owner != request.user and not request.user.is_platform_admin:
        raise PermissionDenied('You do not have permission to edit this equipment listing.')

    pricing = getattr(equipment, 'pricing', None)
    location = getattr(equipment, 'location', None)

    if request.method == 'POST':
        eq_form = EquipmentForm(request.POST, instance=equipment)
        pricing_form = RentalPricingForm(request.POST, instance=pricing, prefix='pricing')
        loc_form = EquipmentLocationForm(request.POST, instance=location, prefix='loc')
        uploaded_images = request.FILES.getlist('images')

        image_error = None
        if uploaded_images:
            try:
                validate_multiple_equipment_images(uploaded_images)
            except ValidationError as exc:
                image_error = exc.message

        if eq_form.is_valid() and pricing_form.is_valid() and loc_form.is_valid() and not image_error:
            with transaction.atomic():
                eq = eq_form.save(commit=False)
                if not request.user.is_platform_admin and eq.approval_status == Equipment.APPROVAL_REJECTED:
                    eq.approval_status = Equipment.APPROVAL_PENDING
                    eq.rejection_reason = ''
                eq.save()

                pr = pricing_form.save(commit=False)
                pr.equipment = eq
                pr.save()

                lc = loc_form.save(commit=False)
                lc.equipment = eq
                lc.save()

                primary_id = request.POST.get('primary_image_id')
                if primary_id:
                    eq.images.update(is_primary=False)
                    eq.images.filter(pk=primary_id).update(is_primary=True)

                existing_count = eq.images.count()
                for idx, img_file in enumerate(uploaded_images):
                    EquipmentImage.objects.create(
                        equipment=eq,
                        image=img_file,
                        alt_text=f"{eq.name} photo",
                        is_primary=(existing_count == 0 and idx == 0),
                        display_order=existing_count + idx,
                    )

            messages.success(request, f"Updated '{equipment.name}' successfully.")
            return redirect('marketplace:manage_listings')

        if image_error:
            messages.error(request, image_error)
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        eq_form = EquipmentForm(instance=equipment)
        pricing_form = RentalPricingForm(instance=pricing, prefix='pricing')
        loc_form = EquipmentLocationForm(instance=location, prefix='loc')

    return render(request, 'marketplace/equipment_form.html', {
        'mode': 'edit',
        'equipment': equipment,
        'eq_form': eq_form,
        'pricing_form': pricing_form,
        'loc_form': loc_form,
        'location_hierarchy': LOCATION_HIERARCHY,
    })


@owner_required
@require_POST
def delete_equipment_image_view(request, pk, image_id):
    equipment = get_object_or_404(Equipment, pk=pk)
    if equipment.owner != request.user and not request.user.is_platform_admin:
        raise PermissionDenied
    image = get_object_or_404(EquipmentImage, pk=image_id, equipment=equipment)
    if equipment.images.count() <= 1:
        messages.warning(request, 'An equipment listing must have at least one image.')
    else:
        was_primary = image.is_primary
        image.delete()
        if was_primary:
            first_remaining = equipment.images.first()
            if first_remaining:
                first_remaining.is_primary = True
                first_remaining.save(update_fields=['is_primary'])
        messages.success(request, 'Image deleted.')
    return redirect('marketplace:edit_equipment', pk=equipment.pk)


@owner_required
def manage_listings_view(request):
    status_filter = request.GET.get('status', '').strip()
    qs = (
        Equipment.objects.filter(owner=request.user)
        .select_related('category', 'subcategory', 'pricing', 'location')
        .prefetch_related('images')
    )
    if status_filter in (Equipment.APPROVAL_PENDING, Equipment.APPROVAL_APPROVED, Equipment.APPROVAL_REJECTED):
        qs = qs.filter(approval_status=status_filter)

    return render(request, 'marketplace/manage_listings.html', {
        'listings': qs,
        'status_filter': status_filter,
        'availability_choices': Equipment.AVAILABILITY_CHOICES,
    })


@owner_required
@require_POST
def toggle_listing_status_view(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    if equipment.owner != request.user and not request.user.is_platform_admin:
        raise PermissionDenied
    new_status = request.POST.get('availability_status')
    valid_statuses = dict(Equipment.AVAILABILITY_CHOICES)
    if new_status in valid_statuses:
        equipment.availability_status = new_status
        equipment.save(update_fields=['availability_status', 'updated_at'])
        messages.success(
            request,
            f"Availability for '{equipment.name}' set to {valid_statuses[new_status]}.",
        )
    else:
        messages.error(request, 'Invalid availability status selected.')
    return redirect('marketplace:manage_listings')


def api_subcategories_view(request):
    cat_id = request.GET.get('category_id')
    qs = EngineeringSubcategory.objects.filter(is_active=True)
    if cat_id:
        qs = qs.filter(category_id=cat_id)
    data = [
        {'id': s.id, 'name': s.name, 'slug': s.slug, 'group_label': s.group_label}
        for s in qs.order_by('display_order', 'group_label', 'name')
    ]
    return JsonResponse({'subcategories': data})


def api_location_hierarchy_view(request):
    return JsonResponse({'locations': LOCATION_HIERARCHY})


def about_view(request):
    return render(request, 'marketplace/about.html')


def how_it_works_view(request):
    return render(request, 'marketplace/how_it_works.html')


def terms_view(request):
    return render(request, 'marketplace/terms.html')


def privacy_view(request):
    return render(request, 'marketplace/privacy.html')


def contact_view(request):
    initial = {}
    if request.user.is_authenticated:
        initial = {
            'name': request.user.get_full_name() or request.user.username,
            'email': request.user.email,
            'phone': request.user.phone,
        }

    if request.method == 'POST':
        form = ContactUsForm(request.POST)
        if form.is_valid():
            msg = form.save(commit=False)
            if request.user.is_authenticated:
                msg.sender = request.user
            msg.message_type = ContactMessage.TYPE_GENERAL
            msg.save()

            admins = User.objects.filter(Q(role=User.ROLE_ADMIN) | Q(is_superuser=True))
            for admin_user in admins:
                notify_user(
                    recipient=admin_user,
                    title=f"Contact message: {msg.subject}",
                    message=f"From {msg.name} ({msg.email})",
                    notification_type=Notification.TYPE_MESSAGE,
                    link_url=reverse('dashboard:admin_dashboard'),
                )
            messages.success(request, 'Thank you for contacting EngineerRent. Our team has received your message.')
            return redirect('marketplace:contact')
        messages.error(request, 'Please correct the errors in the contact form.')
    else:
        form = ContactUsForm(initial=initial)

    return render(request, 'marketplace/contact.html', {'form': form})
