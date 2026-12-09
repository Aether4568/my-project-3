from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import OwnerProfile, User, UserProfile
from marketplace.models import (
    EngineeringCategory,
    Equipment,
    EquipmentLocation,
    RentalPricing,
)

from .models import RentalBooking, Review
from .services import calculate_rental_cost


class RentalsTests(TestCase):
    def setUp(self):
        self.cat = EngineeringCategory.objects.create(name='Mechanical Engineering', slug='mech')
        self.owner = User.objects.create_user(
            username='mech_owner', email='mo@ex.com', password='StrongPass@2026', role=User.ROLE_OWNER
        )
        OwnerProfile.objects.create(user=self.owner, business_or_display_name='Mech Workshop')
        self.student1 = User.objects.create_user(
            username='stu1', email='stu1@ex.com', password='StrongPass@2026', role=User.ROLE_STUDENT
        )
        UserProfile.objects.create(user=self.student1)
        self.student2 = User.objects.create_user(
            username='stu2', email='stu2@ex.com', password='StrongPass@2026', role=User.ROLE_STUDENT
        )
        UserProfile.objects.create(user=self.student2)

        self.eq = Equipment.objects.create(
            owner=self.owner,
            category=self.cat,
            name='Mitutoyo Digital Vernier Caliper',
            description='0-150 mm precision digital caliper.',
            quantity_total=1,
            quantity_available=1,
            availability_status=Equipment.STATUS_AVAILABLE,
            approval_status=Equipment.APPROVAL_APPROVED,
        )
        self.pricing = RentalPricing.objects.create(
            equipment=self.eq,
            daily_price=Decimal('100.00'),
            weekly_price=Decimal('550.00'),
            monthly_price=Decimal('1800.00'),
            security_deposit=Decimal('500.00'),
            minimum_rental_days=1,
        )
        EquipmentLocation.objects.create(
            equipment=self.eq,
            state='Maharashtra',
            district='Pune',
            city='Pune',
            locality='Shivajinagar',
            pin_code='411005',
            public_pickup_location='Workshop Desk 2',
        )

    def test_rental_cost_calculation_tiers(self):
        today = timezone.localdate()
        # 3 days -> 3 * 100 = 300
        c3 = calculate_rental_cost(self.pricing, today, today + timedelta(days=2), quantity=1)
        self.assertEqual(c3['duration_days'], 3)
        self.assertEqual(c3['rental_subtotal'], Decimal('300.00'))
        self.assertEqual(c3['security_deposit'], Decimal('500.00'))

        # 7 days -> weekly rate 550
        c7 = calculate_rental_cost(self.pricing, today, today + timedelta(days=6), quantity=1)
        self.assertEqual(c7['duration_days'], 7)
        self.assertEqual(c7['rental_subtotal'], Decimal('550.00'))

        # 30 days -> monthly rate 1800
        c30 = calculate_rental_cost(self.pricing, today, today + timedelta(days=29), quantity=1)
        self.assertEqual(c30['duration_days'], 30)
        self.assertEqual(c30['rental_subtotal'], Decimal('1800.00'))

    def test_booking_lifecycle_double_booking_protection_and_review(self):
        sd = timezone.localdate() + timedelta(days=1)
        ed = sd + timedelta(days=2)

        # Student 1 books
        self.client.force_login(self.student1)
        res = self.client.post(reverse('rentals:request_booking', kwargs={'slug': self.eq.slug}), {
            'start_date': sd.isoformat(),
            'end_date': ed.isoformat(),
            'quantity': 1,
            'payment_method': RentalBooking.PAYMENT_CASH,
            'project_purpose': 'CAD prototype measurement',
        })
        self.assertRedirects(res, reverse('rentals:my_bookings'), fetch_redirect_response=False)
        booking1 = RentalBooking.objects.get(renter=self.student1)
        self.assertEqual(booking1.status, RentalBooking.STATUS_PENDING)
        self.assertEqual(booking1.rental_subtotal, Decimal('300.00'))

        # Student 2 also requests overlapping dates while booking1 is still pending
        self.client.force_login(self.student2)
        self.client.post(reverse('rentals:request_booking', kwargs={'slug': self.eq.slug}), {
            'start_date': sd.isoformat(),
            'end_date': ed.isoformat(),
            'quantity': 1,
            'payment_method': RentalBooking.PAYMENT_CASH,
        })
        booking2 = RentalBooking.objects.get(renter=self.student2)

        # Owner approves booking1
        self.client.force_login(self.owner)
        self.client.post(reverse('rentals:owner_booking_action', kwargs={'pk': booking1.pk}), {
            'action': 'approve',
        })
        booking1.refresh_from_db()
        self.assertEqual(booking1.status, RentalBooking.STATUS_APPROVED)

        # Owner tries to approve overlapping booking2 -> blocked because quantity_total == 1!
        self.client.post(reverse('rentals:owner_booking_action', kwargs={'pk': booking2.pk}), {
            'action': 'approve',
        })
        booking2.refresh_from_db()
        self.assertEqual(booking2.status, RentalBooking.STATUS_PENDING)

        # New booking attempt by student2 for same dates is also blocked immediately
        self.client.force_login(self.student2)
        conflict_res = self.client.post(reverse('rentals:request_booking', kwargs={'slug': self.eq.slug}), {
            'start_date': sd.isoformat(),
            'end_date': ed.isoformat(),
            'quantity': 1,
            'payment_method': RentalBooking.PAYMENT_CASH,
        })
        self.assertEqual(conflict_res.status_code, 200)
        self.assertContains(conflict_res, 'Only 0 unit(s) available')

        # Owner handover -> active -> student requests return -> owner confirms return -> completed
        self.client.force_login(self.owner)
        self.client.post(reverse('rentals:owner_booking_action', kwargs={'pk': booking1.pk}), {'action': 'handover'})
        booking1.refresh_from_db()
        self.assertEqual(booking1.status, RentalBooking.STATUS_ACTIVE)

        self.client.force_login(self.student1)
        self.client.post(reverse('rentals:request_return', kwargs={'pk': booking1.pk}))
        booking1.refresh_from_db()
        self.assertEqual(booking1.status, RentalBooking.STATUS_RETURN_REQUESTED)

        self.client.force_login(self.owner)
        self.client.post(reverse('rentals:owner_booking_action', kwargs={'pk': booking1.pk}), {'action': 'confirm_return'})
        booking1.refresh_from_db()
        self.assertEqual(booking1.status, RentalBooking.STATUS_COMPLETED)
        self.assertEqual(booking1.payment_status, RentalBooking.PAY_STATUS_REFUNDED)

        # Student 1 leaves a review
        self.client.force_login(self.student1)
        rev_res = self.client.post(reverse('rentals:submit_review', kwargs={'pk': booking1.pk}), {
            'rating': 5,
            'title': 'Accurate caliper and smooth pickup',
            'comment': 'Calibrated nicely, deposit returned immediately.',
        })
        self.assertRedirects(
            rev_res, reverse('marketplace:equipment_detail', kwargs={'slug': self.eq.slug}), fetch_redirect_response=False
        )
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.review_count, 1)
        self.assertEqual(self.eq.average_rating, Decimal('5.00'))
        self.assertTrue(Review.objects.filter(booking=booking1).exists())

    def test_dashboards_render_200_for_authorized_roles(self):
        self.client.force_login(self.student1)
        self.assertEqual(self.client.get(reverse('dashboard:student')).status_code, 200)
        self.assertEqual(self.client.get(reverse('rentals:my_bookings')).status_code, 200)
        self.assertEqual(self.client.get(reverse('marketplace:favourites')).status_code, 200)
        self.assertEqual(self.client.get(reverse('notifications:list')).status_code, 200)

        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse('dashboard:owner')).status_code, 200)
        self.assertEqual(self.client.get(reverse('marketplace:manage_listings')).status_code, 200)
        self.assertEqual(self.client.get(reverse('rentals:owner_requests')).status_code, 200)
