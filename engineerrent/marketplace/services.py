from decimal import Decimal, InvalidOperation

from django.db.models import Q

from .location_data import haversine_km, lookup_coordinates
from .models import Equipment


def _parse_float(value):
    if value in (None, ''):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_decimal(value):
    if value in (None, ''):
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, TypeError, ValueError):
        return None


def resolve_user_coordinates(request, params):
    """
    Determine reference coordinates from:
    1) Explicit lat/lng query parameters (browser geolocation or map click)
    2) Selected location filters (pin_code / locality / city)
    3) Authenticated user's saved profile coordinates
    Returns (lat, lng, source_label).
    """
    lat = _parse_float(params.get('lat'))
    lng = _parse_float(params.get('lng'))
    if lat is not None and lng is not None:
        return lat, lng, 'Your Current Location'

    state = (params.get('state') or '').strip()
    district = (params.get('district') or '').strip()
    city = (params.get('city') or '').strip()
    locality = (params.get('locality') or '').strip()
    pin_code = (params.get('pin_code') or '').strip()

    if any([pin_code, locality, city]):
        c_lat, c_lng = lookup_coordinates(state, district, city, locality, pin_code)
        if c_lat is not None and c_lng is not None:
            label = locality or city or f"PIN {pin_code}"
            return c_lat, c_lng, label

    if request.user.is_authenticated and hasattr(request.user, 'user_profile'):
        up = request.user.user_profile
        if up.latitude is not None and up.longitude is not None:
            return float(up.latitude), float(up.longitude), up.city or 'Saved Profile Location'

    return None, None, None


def filter_and_sort_equipment(request, base_queryset=None, forced_category=None):
    """
    Shared search, filter, distance computation, and sorting pipeline.
    Returns a dict with:
      - equipments: list of Equipment instances (annotated with .distance_km when coords available)
      - ref_lat, ref_lng, ref_label
      - filters: normalized active filter dict
    """
    params = request.GET
    if base_queryset is None:
        qs = (
            Equipment.objects.filter(
                approval_status=Equipment.APPROVAL_APPROVED,
                owner__is_suspended=False,
            )
            .select_related(
                'owner', 'owner__owner_profile', 'category', 'subcategory', 'pricing', 'location'
            )
            .prefetch_related('images')
        )
    else:
        qs = base_queryset

    q = (params.get('q') or '').strip()
    category_slug = forced_category.slug if forced_category else (params.get('category') or '').strip()
    subcategory_slug = (params.get('subcategory') or '').strip()
    condition = (params.get('condition') or '').strip()
    availability = (params.get('availability') or '').strip()
    duration = (params.get('duration') or '').strip()
    min_price = _parse_decimal(params.get('min_price'))
    max_price = _parse_decimal(params.get('max_price'))

    state = (params.get('state') or '').strip()
    district = (params.get('district') or '').strip()
    city = (params.get('city') or '').strip()
    locality = (params.get('locality') or '').strip()
    pin_code = (params.get('pin_code') or '').strip()
    max_distance_km = _parse_float(params.get('distance'))
    sort_by = (params.get('sort') or '').strip()

    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(product_type__icontains=q)
            | Q(brand__icontains=q)
            | Q(model_number__icontains=q)
            | Q(description__icontains=q)
            | Q(category__name__icontains=q)
            | Q(subcategory__name__icontains=q)
            | Q(location__city__icontains=q)
            | Q(location__locality__icontains=q)
            | Q(location__state__icontains=q)
            | Q(location__pin_code__icontains=q)
            | Q(owner__owner_profile__business_or_display_name__icontains=q)
        )

    if category_slug:
        qs = qs.filter(category__slug=category_slug)

    if subcategory_slug:
        qs = qs.filter(subcategory__slug=subcategory_slug)

    if condition:
        qs = qs.filter(condition=condition)

    if availability:
        qs = qs.filter(availability_status=availability)

    if min_price is not None:
        if duration == 'weekly':
            qs = qs.filter(pricing__weekly_price__gte=min_price)
        elif duration == 'monthly':
            qs = qs.filter(pricing__monthly_price__gte=min_price)
        else:
            qs = qs.filter(pricing__daily_price__gte=min_price)

    if max_price is not None:
        if duration == 'weekly':
            qs = qs.filter(pricing__weekly_price__lte=max_price)
        elif duration == 'monthly':
            qs = qs.filter(pricing__monthly_price__lte=max_price)
        else:
            qs = qs.filter(pricing__daily_price__lte=max_price)

    if duration == 'weekly':
        qs = qs.filter(pricing__weekly_price__isnull=False)
    elif duration == 'monthly':
        qs = qs.filter(pricing__monthly_price__isnull=False)

    # Apply text location filters only if user did not ask for radius-only geo search
    if state:
        qs = qs.filter(location__state__icontains=state)
    if district:
        qs = qs.filter(location__district__icontains=district)
    if city and not max_distance_km:
        qs = qs.filter(location__city__icontains=city)
    if locality and not max_distance_km:
        qs = qs.filter(location__locality__icontains=locality)
    if pin_code and not max_distance_km:
        qs = qs.filter(location__pin_code__istartswith=pin_code)

    if sort_by == 'price_low':
        qs = qs.order_by('pricing__daily_price', '-created_at')
    elif sort_by == 'price_high':
        qs = qs.order_by('-pricing__daily_price', '-created_at')
    elif sort_by == 'highest_rated':
        qs = qs.order_by('-average_rating', '-review_count', '-created_at')
    else:
        qs = qs.order_by('-created_at')

    ref_lat, ref_lng, ref_label = resolve_user_coordinates(request, params)
    items = list(qs)

    for eq in items:
        eq.distance_km = None
        if ref_lat is not None and ref_lng is not None and hasattr(eq, 'location'):
            loc = eq.location
            if loc.latitude is not None and loc.longitude is not None:
                eq.distance_km = haversine_km(ref_lat, ref_lng, loc.latitude, loc.longitude)

    if max_distance_km is not None and ref_lat is not None and ref_lng is not None:
        items = [
            eq for eq in items
            if eq.distance_km is not None and eq.distance_km <= max_distance_km
        ]

    if sort_by == 'nearest' and ref_lat is not None and ref_lng is not None:
        items.sort(key=lambda x: (x.distance_km is None, x.distance_km if x.distance_km is not None else 999999))

    return {
        'equipments': items,
        'ref_lat': ref_lat,
        'ref_lng': ref_lng,
        'ref_label': ref_label,
        'filters': {
            'q': q,
            'category': category_slug,
            'subcategory': subcategory_slug,
            'condition': condition,
            'availability': availability,
            'duration': duration,
            'min_price': params.get('min_price', ''),
            'max_price': params.get('max_price', ''),
            'state': state,
            'district': district,
            'city': city,
            'locality': locality,
            'pin_code': pin_code,
            'distance': params.get('distance', ''),
            'sort': sort_by or 'recent',
            'lat': params.get('lat', ''),
            'lng': params.get('lng', ''),
        },
    }
