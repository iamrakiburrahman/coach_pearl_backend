import datetime
from decimal import Decimal
from django.utils.timezone import now
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase
from rest_framework import status
from unittest.mock import patch, MagicMock
from apps.coaches.models import (
    CoachProfile, CoachCertification, Availability, Unavailability, Service,
    Schedule, BookingSession, BookingRescheduleRequest, CoachStripeAccount, CoachWallet, PayoutRequest, WalletTransaction,
    BiddingSession, BiddingSlot, CoachBid, BiddingLotteryTicket, BiddingTicketPurchase
)
from apps.finance.models import ServicePayment
from apps.accounts.services.profile import is_profile_complete

User = get_user_model()

class CoachOnboardingAPITest(APITestCase):
    def setUp(self):
        # Create a coach user
        self.coach_user = User.objects.create_user(
            email="coach@example.com",
            password="coachpassword123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Pearl",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )

        # Create a normal user
        self.normal_user = User.objects.create_user(
            email="user@example.com",
            password="userpassword123",
            role="user"
        )

        # URLs
        self.profile_url = reverse('coach-profile')
        self.cert_list_url = reverse('coach-certification-list')
        self.avail_list_url = reverse('coach-availability-list')
        self.unavail_list_url = reverse('coach-unavailability-list')
        self.service_list_url = reverse('coach-service-list')
        self.service_bulk_url = reverse('coach-service-bulk')

    def test_unauthenticated_cannot_access_coach_endpoints(self):
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_normal_user_cannot_access_coach_endpoints(self):
        self.client.force_authenticate(user=self.normal_user)
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_get_coach_profile(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], "Coach Pearl")
        self.assertEqual(response.data['id'], str(self.coach_user.id))
        self.assertFalse(response.data['profile_completed'])

    def test_get_coach_profile_detail_by_id(self):
        self.client.force_authenticate(user=self.normal_user)
        detail_url = reverse('coach-profile-detail', kwargs={'id': self.coach_user.id})
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], "Coach Pearl")
        self.assertEqual(response.data['id'], str(self.coach_user.id))

    def test_get_coach_profile_detail_by_id_for_non_coach_returns_404(self):
        self.client.force_authenticate(user=self.coach_user)
        detail_url = reverse('coach-profile-detail', kwargs={'id': self.normal_user.id})
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_patch_coach_profile(self):
        self.client.force_authenticate(user=self.coach_user)
        payload = {
            "name": "Updated Coach Pearl",
            "location": "New York, USA",
            "specialties": ["Life Coaching", "Relationship Coaching"],
            "coaching_styles": ["Empathetic & Soft", "Direct & Honest"],
            "expertise_level": "3-5 Years",
            "years_of_experience": 5,
            "elevator_pitch": "I help you find your soulmate.",
            "bio": "A deeper philosophy about life.",
            "per_minute_rate": "2.50",
            "per_text_rate": "1.00",
            "cancellation_policy": "No refund within 24 hours.",
            "cancellation_prior": "24h",
            "profile_completed": True
        }
        response = self.client.patch(self.profile_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.coach_profile.refresh_from_db()
        self.assertEqual(self.coach_profile.name, "Updated Coach Pearl")
        self.assertEqual(self.coach_profile.location, "New York, USA")
        self.assertEqual(self.coach_profile.specialties, ["Life Coaching", "Relationship Coaching"])
        self.assertEqual(self.coach_profile.coaching_styles, ["Empathetic & Soft", "Direct & Honest"])
        self.assertEqual(self.coach_profile.expertise_level, "3-5 Years")
        self.assertEqual(self.coach_profile.years_of_experience, 5)
        self.assertTrue(self.coach_profile.profile_completed)

        # Check if is_profile_complete returns True now
        self.assertTrue(is_profile_complete(self.coach_user))

    def test_patch_coach_profile_multipart_with_avatar_and_lists(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.force_authenticate(user=self.coach_user)
        tiny_gif = (
            b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00"
            b"\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00"
            b"\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
        )
        avatar = SimpleUploadedFile("coach_pic.gif", tiny_gif, content_type="image/gif")
        response = self.client.patch(
            self.profile_url,
            {
                "name": "Multipart Coach",
                "specialties": ["Life Coaching", "Relationship Coaching"],
                "coaching_styles": ["Empathetic & Soft"],
                "avatar": avatar,
            },
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.coach_profile.refresh_from_db()
        self.assertEqual(self.coach_profile.name, "Multipart Coach")
        self.assertEqual(self.coach_profile.specialties, ["Life Coaching", "Relationship Coaching"])
        self.assertEqual(self.coach_profile.coaching_styles, ["Empathetic & Soft"])
        self.assertTrue(bool(self.coach_profile.avatar))

    def test_invalid_specialties_and_styles(self):
        self.client.force_authenticate(user=self.coach_user)
        
        # Invalid specialty
        payload = {
            "specialties": ["invalid_specialty"]
        }
        response = self.client.patch(self.profile_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid style
        payload = {
            "coaching_styles": ["invalid_style"]
        }
        response = self.client.patch(self.profile_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_certification_upload_and_delete(self):
        self.client.force_authenticate(user=self.coach_user)
        
        # Upload a dummy file
        test_file = SimpleUploadedFile("cert.pdf", b"file_content", content_type="application/pdf")
        payload = {
            "file": test_file,
            "name": "Yoga Certification"
        }
        response = self.client.post(self.cert_list_url, payload, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        cert_id = response.data['id']
        self.assertTrue(CoachCertification.objects.filter(id=cert_id).exists())

        # List certifications
        response = self.client.get(self.cert_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['name'], "Yoga Certification")

        # Delete certification
        detail_url = reverse('coach-certification-detail', kwargs={'id': cert_id})
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CoachCertification.objects.filter(id=cert_id).exists())

    def test_availability_management(self):
        self.client.force_authenticate(user=self.coach_user)

        payload = {
            "day_of_week": "monday",
            "start_time": "09:00:00",
            "end_time": "12:00:00"
        }
        response = self.client.post(self.avail_list_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        avail_id = response.data['id']
        # Day of week should be saved uppercase
        self.assertEqual(response.data['day_of_week'], "MONDAY")

        # Invalid day
        payload['day_of_week'] = "funday"
        response = self.client.post(self.avail_list_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid start/end times
        payload['day_of_week'] = "monday"
        payload['start_time'] = "13:00:00"
        payload['end_time'] = "12:00:00"
        response = self.client.post(self.avail_list_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # List availabilities
        response = self.client.get(self.avail_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

        # Delete
        detail_url = reverse('coach-availability-detail', kwargs={'id': avail_id})
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Availability.objects.filter(id=avail_id).exists())

    def test_unavailability_management(self):
        self.client.force_authenticate(user=self.coach_user)

        payload = {
            "start_date": "2026-08-31",
            "end_date": "2026-08-31",
            "start_time": "12:00:00",
            "end_time": "17:00:00"
        }
        response = self.client.post(self.unavail_list_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        unavail_id = response.data['id']

        # Invalid dates
        payload['start_date'] = "2026-09-01"
        payload['end_date'] = "2026-08-31"
        response = self.client.post(self.unavail_url_for_post_or_detail(unavail_id) if False else self.unavail_list_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Delete
        detail_url = reverse('coach-unavailability-detail', kwargs={'id': unavail_id})
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Unavailability.objects.filter(id=unavail_id).exists())

    def test_service_bulk_save(self):
        self.client.force_authenticate(user=self.coach_user)

        # Create initial service
        initial_service = Service.objects.create(
            coach=self.coach_profile,
            title="Old Service",
            duration=30,
            price=100.00
        )

        payload = [
            # Updating existing service
            {
                "id": str(initial_service.id),
                "title": "Updated Old Service",
                "duration": 45,
                "price": "120.00"
            },
            # Creating new service
            {
                "title": "New Service Option",
                "duration": 60,
                "price": "180.00"
            }
        ]

        response = self.client.post(self.service_bulk_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

        # Check in DB
        initial_service.refresh_from_db()
        self.assertEqual(initial_service.title, "Updated Old Service")
        self.assertEqual(initial_service.duration, 45)

        new_services = Service.objects.filter(coach=self.coach_profile)
        self.assertEqual(new_services.count(), 2)

        # Send empty array to bulk endpoint, should delete all services
        response = self.client.post(self.service_bulk_url, [], format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)
        self.assertEqual(Service.objects.filter(coach=self.coach_profile).count(), 0)

    def test_coach_list_search(self):
        other_coach_user = User.objects.create_user(
            email="othercoach@example.com",
            password="coachpassword123",
            role="coach"
        )
        CoachProfile.objects.create(
            user=other_coach_user,
            name="Coach Diamond",
            location="Los Angeles, USA",
            specialties=["Life Coaching"],
            coaching_styles=["Direct & Honest"],
            description="Helping with career growth.",
            bio="Focus on results and action plans.",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )

        self.client.force_authenticate(user=self.normal_user)
        coach_list_url = reverse('coach-list')

        # 1. Search for "Pearl" -> returns only Coach Pearl
        response = self.client.get(coach_list_url, {"query": "Pearl"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], "Coach Pearl")
        self.assertEqual(response.data['results'][0]['id'], str(self.coach_user.id))
 
        # 2. Search for "Los Angeles" -> returns only Coach Diamond
        response = self.client.get(coach_list_url, {"query": "Los Angeles"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], "Coach Diamond")
        self.assertEqual(response.data['results'][0]['id'], str(other_coach_user.id))
 
        # 3. Search for a specialty -> returns Coach Diamond
        response = self.client.get(coach_list_url, {"query": "Life Coaching"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], "Coach Diamond")
        self.assertEqual(response.data['results'][0]['id'], str(other_coach_user.id))

        # 4. Search for "nonexistent" -> returns 0 results
        response = self.client.get(coach_list_url, {"query": "nonexistent"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)

    def test_coach_list_has_booked_before(self):
        other_coach_user = User.objects.create_user(
            email="othercoach_booked@example.com",
            password="coachpassword123",
            role="coach"
        )
        other_coach_profile = CoachProfile.objects.create(
            user=other_coach_user,
            name="Coach Ruby",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )
        another_user = User.objects.create_user(
            email="anotheruser@example.com",
            password="userpassword123",
            role="user"
        )

        coach_list_url = reverse('coach-list')

        # 1. Before any booking: has_booked_before is False for all coaches
        self.client.force_authenticate(user=self.normal_user)
        response = self.client.get(coach_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for coach_item in response.data['results']:
            self.assertIn('has_booked_before', coach_item)
            self.assertFalse(coach_item['has_booked_before'])

        # 2. Create a service, schedule, and booking for self.normal_user with self.coach_profile
        service = Service.objects.create(
            coach=self.coach_profile,
            title="1-on-1 Consultation",
            duration=30,
            price=Decimal("50.00")
        )
        schedule = Schedule.objects.create(
            coach=self.coach_profile,
            start_time=now() + datetime.timedelta(days=1),
            end_time=now() + datetime.timedelta(days=1, minutes=30)
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=schedule,
            status="CONFIRMED"
        )

        # 3. self.normal_user now has has_booked_before=True for self.coach_profile, but False for other_coach_profile
        response = self.client.get(coach_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        coaches_by_id = {c['id']: c for c in response.data['results']}
        self.assertTrue(coaches_by_id[str(self.coach_user.id)]['has_booked_before'])
        self.assertFalse(coaches_by_id[str(other_coach_user.id)]['has_booked_before'])

        # 4. another_user who hasn't booked has has_booked_before=False for all coaches
        self.client.force_authenticate(user=another_user)
        response = self.client.get(coach_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for coach_item in response.data['results']:
            self.assertFalse(coach_item['has_booked_before'])

    def test_coach_reviews(self):
        reviews_url = reverse('coach-review-list-create', kwargs={'id': self.coach_user.id})

        # 1. Non-authenticated user cannot review or view reviews
        response = self.client.post(reviews_url, {"rating": 5, "review": "Great coach!"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        response = self.client.get(reviews_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # 2. Coach role cannot review (POST forbidden)
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(reviews_url, {"rating": 5, "review": "Cannot review myself!"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # 2b. Another coach role cannot review either
        other_coach_user = User.objects.create_user(
            email="othercoach2@example.com",
            password="coachpassword123",
            role="coach"
        )
        self.client.force_authenticate(user=other_coach_user)
        response = self.client.post(reviews_url, {"rating": 4, "review": "Coach reviewing coach!"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # 3. Create review successfully with user role
        self.client.force_authenticate(user=self.normal_user)
        # Create user profile first so serializer won't fail getting profile fields
        from apps.user.models import UserProfile
        UserProfile.objects.get_or_create(user=self.normal_user, full_name="Normal User")

        service = Service.objects.create(
            coach=self.coach_profile,
            title="1-on-1 Consultation",
            duration=30,
            price=Decimal("50.00")
        )
        schedule = Schedule.objects.create(
            coach=self.coach_profile,
            start_time=now() - datetime.timedelta(days=1),
            end_time=now() - datetime.timedelta(days=1, minutes=-30)
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=schedule,
            status="COMPLETED"
        )

        response = self.client.post(reviews_url, {"rating": 5, "review": "Excellent!"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['rating'], 5)
        self.assertEqual(response.data['review'], "Excellent!")

        # Check update on CoachProfile
        self.coach_profile.refresh_from_db()
        self.assertEqual(float(self.coach_profile.rating), 5.00)
        self.assertEqual(self.coach_profile.total_reviews, 1)

        # 4. Same user cannot review again (one review only)
        response = self.client.post(reviews_url, {"rating": 4, "review": "Again!"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # 5. List reviews paginated, check extra rating statistics fields
        response = self.client.get(reviews_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('results', response.data)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['total_ratings'], 1)
        self.assertEqual(float(response.data['average_rating']), 5.00)

    def test_list_available_slots_success(self):
        from apps.coaches.models import Schedule, BookingSession
        import datetime
        from django.utils.timezone import now

        self.client.force_authenticate(user=self.normal_user)

        # 1. Create service
        service = Service.objects.create(
            coach=self.coach_profile,
            title="Life Coaching Session",
            duration=30,
            price=50.00
        )

        # 2. Setup Availability on Monday
        Availability.objects.create(
            coach=self.coach_profile,
            day_of_week="MONDAY",
            start_time=datetime.time(9, 0),
            end_time=datetime.time(12, 0)
        )

        # Find next Monday (strictly in the future)
        today = now().date()
        days_ahead = 0 - today.weekday()
        if days_ahead <= 0:
            days_ahead += 7
        next_monday = today + datetime.timedelta(days=days_ahead)

        url = reverse('available-slots')
        response = self.client.get(url, {
            'service_id': str(service.id),
            'date': next_monday.strftime('%Y-%m-%d')
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Expected slots: 09:00-09:30, 09:30-10:00, 10:00-10:30, 10:30-11:00, 11:00-11:30, 11:30-12:00 (6 slots)
        self.assertEqual(len(response.data), 6)
        self.assertEqual(response.data[0]['start_time'], f"{next_monday}T09:00:00Z")

    def test_list_available_slots_past_date_fails(self):
        self.client.force_authenticate(user=self.normal_user)

        service = Service.objects.create(
            coach=self.coach_profile,
            title="Life Coaching Session",
            duration=30,
            price=50.00
        )

        # A date in the past
        past_date = "2020-01-01"

        url = reverse('available-slots')
        response = self.client.get(url, {
            'service_id': str(service.id),
            'date': past_date
        })

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("date", response.data)

    def test_list_available_slots_filtered_by_unavailability_and_bookings(self):
        from apps.coaches.models import Schedule, BookingSession
        import datetime
        from django.utils.timezone import now, make_aware, get_current_timezone

        self.client.force_authenticate(user=self.normal_user)

        # 1. Create service
        service = Service.objects.create(
            coach=self.coach_profile,
            title="Life Coaching Session",
            duration=30,
            price=50.00
        )

        # 2. Setup Availability on Monday
        Availability.objects.create(
            coach=self.coach_profile,
            day_of_week="MONDAY",
            start_time=datetime.time(9, 0),
            end_time=datetime.time(12, 0)
        )

        # Find next Monday
        today = now().date()
        days_ahead = 0 - today.weekday()
        if days_ahead <= 0:
            days_ahead += 7
        next_monday = today + datetime.timedelta(days=days_ahead)

        # 3. Setup Unavailability on Monday: 10:00 to 11:00
        Unavailability.objects.create(
            coach=self.coach_profile,
            start_date=next_monday,
            end_date=next_monday,
            start_time=datetime.time(10, 0),
            end_time=datetime.time(11, 0)
        )

        # 4. Setup Booking on Monday: 11:00 to 11:30
        tz = get_current_timezone()
        schedule_start = make_aware(datetime.datetime.combine(next_monday, datetime.time(11, 0)), tz)
        schedule_end = make_aware(datetime.datetime.combine(next_monday, datetime.time(11, 30)), tz)
        
        schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Booking Schedule",
            start_time=schedule_start,
            end_time=schedule_end
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=schedule,
            status='CONFIRMED'
        )

        # 5. Setup CANCELLED Booking on Monday: 11:30 to 12:00 (should not block slot)
        cancelled_start = make_aware(datetime.datetime.combine(next_monday, datetime.time(11, 30)), tz)
        cancelled_end = make_aware(datetime.datetime.combine(next_monday, datetime.time(12, 0)), tz)
        
        cancelled_schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Cancelled Schedule",
            start_time=cancelled_start,
            end_time=cancelled_end
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=cancelled_schedule,
            status='CANCELLED'
        )

        url = reverse('available-slots')
        response = self.client.get(url, {
            'service_id': str(service.id),
            'date': next_monday.strftime('%Y-%m-%d')
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Total slots = 6. 
        # Blocked: 
        # - Unavailability 10:00-11:00 (blocks 10:00-10:30, 10:30-11:00) -> 2 slots
        # - Active booking 11:00-11:30 -> 1 slot
        # - Cancelled booking 11:30-12:00 -> 0 slots blocked
        # Expected remaining: 09:00-09:30, 09:30-10:00, 11:30-12:00 (3 slots)
        self.assertEqual(len(response.data), 3)
        self.assertEqual(response.data[0]['start_time'], f"{next_monday}T09:00:00Z")
        self.assertEqual(response.data[1]['start_time'], f"{next_monday}T09:30:00Z")
        self.assertEqual(response.data[2]['start_time'], f"{next_monday}T11:30:00Z")

    def test_normal_user_can_list_coach_services(self):
        self.client.force_authenticate(user=self.normal_user)

        # Create services for coach
        Service.objects.create(
            coach=self.coach_profile,
            title="Service A",
            duration=30,
            price=50.00
        )
        Service.objects.create(
            coach=self.coach_profile,
            title="Service B",
            duration=45,
            price=75.00
        )

        # GET services with coach_id
        url = reverse('coach-service-list')
        response = self.client.get(url, {'coach_id': str(self.coach_user.id)})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_normal_user_without_coach_id_returns_empty_services(self):
        self.client.force_authenticate(user=self.normal_user)

        url = reverse('coach-service-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_initiate_booking_success(self):
        from apps.coaches.models import Schedule, BookingSession
        from apps.finance.models import ServicePayment
        import datetime
        from django.utils.timezone import now

        self.client.force_authenticate(user=self.normal_user)

        # Setup service and availability
        service = Service.objects.create(
            coach=self.coach_profile,
            title="Hourly Consulting",
            duration=60,
            price=100.00
        )
        Availability.objects.create(
            coach=self.coach_profile,
            day_of_week="MONDAY",
            start_time=datetime.time(9, 0),
            end_time=datetime.time(12, 0)
        )

        today = now().date()
        days_ahead = 0 - today.weekday()
        if days_ahead <= 0:
            days_ahead += 7
        next_monday = today + datetime.timedelta(days=days_ahead)

        url = reverse('book-service')
        payload = {
            'service_id': str(service.id),
            'date': next_monday.strftime('%Y-%m-%d'),
            'start_time': '09:30:00'
        }

        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('booking_id', response.data)
        self.assertEqual(float(response.data['amount']), 100.00)
        self.assertEqual(response.data['payment_status'], "PENDING")
        self.assertTrue(response.data['payment_link'].startswith("https://checkout.stripe.com/"))

        # Verify DB entries
        booking = BookingSession.objects.get(id=response.data['booking_id'])
        self.assertEqual(booking.status, "PENDING")
        self.assertEqual(booking.schedule.start_time.strftime('%H:%M:%S'), '09:30:00')
        self.assertEqual(booking.schedule.end_time.strftime('%H:%M:%S'), '10:30:00')

        payment = ServicePayment.objects.get(booking=booking)
        self.assertEqual(payment.status, "PENDING")
        self.assertIsNone(payment.paid_at)

    def test_initiate_booking_overlapping_slot_fails(self):
        from apps.coaches.models import Schedule, BookingSession
        import datetime
        from django.utils.timezone import now, make_aware, get_current_timezone

        self.client.force_authenticate(user=self.normal_user)

        # Setup service and availability
        service = Service.objects.create(
            coach=self.coach_profile,
            title="Consulting",
            duration=30,
            price=50.00
        )
        Availability.objects.create(
            coach=self.coach_profile,
            day_of_week="MONDAY",
            start_time=datetime.time(9, 0),
            end_time=datetime.time(12, 0)
        )

        today = now().date()
        days_ahead = 0 - today.weekday()
        if days_ahead <= 0:
            days_ahead += 7
        next_monday = today + datetime.timedelta(days=days_ahead)

        # Create an existing booking from 10:00 to 10:30
        tz = get_current_timezone()
        start_time = make_aware(datetime.datetime.combine(next_monday, datetime.time(10, 0)), tz)
        end_time = make_aware(datetime.datetime.combine(next_monday, datetime.time(10, 30)), tz)
        schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Booked Slot",
            start_time=start_time,
            end_time=end_time
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=schedule,
            status='CONFIRMED'
        )

        url = reverse('book-service')
        
        # Try booking overlapping slot (10:15 to 10:45)
        payload = {
            'service_id': str(service.id),
            'date': next_monday.strftime('%Y-%m-%d'),
            'start_time': '10:15:00'
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_coach_role_cannot_book_session(self):
        self.client.force_authenticate(user=self.coach_user)

        service = Service.objects.create(
            coach=self.coach_profile,
            title="Consulting",
            duration=30,
            price=50.00
        )

        url = reverse('book-service')
        payload = {
            'service_id': str(service.id),
            'date': '2026-08-31',
            'start_time': '10:00:00'
        }
        response = self.client.post(url, payload, format='json')
        # Only 'user' role is allowed to book, so 'coach' role gets 403
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_upcoming_sessions_list_success(self):
        from apps.coaches.models import Schedule, BookingSession
        from django.utils.timezone import now
        import datetime

        self.client.force_authenticate(user=self.coach_user)

        service = Service.objects.create(
            coach=self.coach_profile,
            title="Service A",
            duration=30,
            price=50.00
        )

        # 1. Upcoming confirmed session (1 hour ahead)
        sch1 = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 1",
            start_time=now() + datetime.timedelta(hours=1),
            end_time=now() + datetime.timedelta(hours=1, minutes=30)
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=sch1,
            status='CONFIRMED'
        )

        # 2. Upcoming pending session (2 hours ahead)
        sch2 = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 2",
            start_time=now() + datetime.timedelta(hours=2),
            end_time=now() + datetime.timedelta(hours=2, minutes=30)
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=sch2,
            status='PENDING'
        )

        # 3. Past confirmed session (should be excluded)
        sch3 = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 3",
            start_time=now() - datetime.timedelta(hours=2),
            end_time=now() - datetime.timedelta(hours=1, minutes=30)
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=sch3,
            status='CONFIRMED'
        )

        # 4. Cancelled upcoming session (should be excluded)
        sch4 = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 4",
            start_time=now() + datetime.timedelta(hours=3),
            end_time=now() + datetime.timedelta(hours=3, minutes=30)
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=sch4,
            status='CANCELLED'
        )

        url = reverse('upcoming-sessions')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Expected only upcoming CONFIRMED and PENDING sessions
        self.assertEqual(response.data['count'], 2)
        # Check chronological order (closest first)
        results = response.data['results']
        self.assertEqual(results[0]['title'], "Session 1")
        self.assertEqual(results[1]['title'], "Session 2")

    def test_upcoming_sessions_unauthorized_for_users(self):
        self.client.force_authenticate(user=self.normal_user)
        url = reverse('upcoming-sessions')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_upcoming_sessions_unauthenticated_fails(self):
        url = reverse('upcoming-sessions')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_upcoming_sessions_list_search_and_ordering(self):
        from apps.coaches.models import Schedule, BookingSession
        from apps.user.models import UserProfile
        from django.utils.timezone import now
        import datetime

        self.client.force_authenticate(user=self.coach_user)

        # Create user profiles
        UserProfile.objects.create(user=self.normal_user, full_name="Alice Smith", profile_completed=True)

        user2 = User.objects.create_user(
            email="user2@example.com",
            password="userpassword123",
            role="user"
        )
        UserProfile.objects.create(user=user2, full_name="Miles Esther", profile_completed=True)

        service = Service.objects.create(
            coach=self.coach_profile,
            title="Service A",
            duration=30,
            price=20.00
        )

        # 1. Upcoming session for Miles Esther (1 hour ahead)
        sch1 = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 1",
            start_time=now() + datetime.timedelta(hours=1),
            end_time=now() + datetime.timedelta(hours=1, minutes=30)
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=user2,
            service=service,
            schedule=sch1,
            status='CONFIRMED'
        )

        # 2. Upcoming session for Alice Smith (2 hours ahead)
        sch2 = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 2",
            start_time=now() + datetime.timedelta(hours=2),
            end_time=now() + datetime.timedelta(hours=2, minutes=30)
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=service,
            schedule=sch2,
            status='CONFIRMED'
        )

        url = reverse('upcoming-sessions')

        # Test Search (Miles Esther)
        response = self.client.get(url, {'search': 'Esther'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['client_name'], "Miles Esther")

        # Test Ordering (ascending start_time by default)
        response = self.client.get(url)
        self.assertEqual(response.data['results'][0]['title'], "Session 1")
        self.assertEqual(response.data['results'][1]['title'], "Session 2")

        # Test Ordering descending (-date)
        response = self.client.get(url, {'ordering': '-date'})
        self.assertEqual(response.data['results'][0]['title'], "Session 2")
        self.assertEqual(response.data['results'][1]['title'], "Session 1")


class CoachEarningStatsAPITest(APITestCase):
    def setUp(self):
        # Create users
        self.coach_user = User.objects.create_user(
            email="coach2@example.com",
            password="coachpassword123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Miles Esther",
            rating=0.00,
            total_reviews=0,
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )
        self.normal_user = User.objects.create_user(
            email="user2@example.com",
            password="userpassword123",
            role="user"
        )
        # Create user profile
        from apps.user.models import UserProfile
        UserProfile.objects.get_or_create(user=self.normal_user, defaults={"full_name": "John Doe", "avatar": "john_avatar.png"})

        # Create services
        self.service_30 = Service.objects.create(
            coach=self.coach_profile,
            title="30 min session",
            duration=30,
            price=400.00
        )
        self.service_60 = Service.objects.create(
            coach=self.coach_profile,
            title="60 min session",
            duration=60,
            price=100.00
        )

        self.other_user = User.objects.create_user(
            email="user3@example.com",
            password="userpassword123",
            role="user"
        )
        UserProfile.objects.get_or_create(user=self.other_user, defaults={"full_name": "Jane Smith", "avatar": "jane_avatar.png"})

        # Create schedules and bookings
        from apps.finance.models import ServicePayment
        from django.utils.timezone import make_aware, get_current_timezone

        # Define timezones and dates
        tz = get_current_timezone()
        
        # 1. Booking in current month
        current_dt = now()
        self.test_date = datetime.date(2026, 4, 12)
        start_time_val = make_aware(datetime.datetime(2026, 4, 12, 9, 30), tz)
        end_time_val = make_aware(datetime.datetime(2026, 4, 12, 10, 0), tz)

        schedule_current = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 1",
            start_time=start_time_val,
            end_time=end_time_val
        )
        self.booking_completed = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=self.service_30,
            schedule=schedule_current,
            status='COMPLETED'
        )
        # Payment succeeded in current month (paid today)
        self.payment_current = ServicePayment.objects.create(
            booking=self.booking_completed,
            user=self.normal_user,
            coach=self.coach_profile,
            amount=400.00,
            status='SUCCEEDED',
            paid_at=current_dt,
            transaction_id="tx_current_123"
        )

        # 2. Booking in past month (e.g. 60 days ago)
        past_dt = current_dt - datetime.timedelta(days=60)
        past_start = past_dt.replace(hour=10, minute=0, second=0)
        past_end = past_dt.replace(hour=11, minute=0, second=0)
        schedule_past = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 2",
            start_time=past_start,
            end_time=past_end
        )
        self.booking_past_completed = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.other_user,
            service=self.service_60,
            schedule=schedule_past,
            status='COMPLETED'
        )
        # Payment succeeded in past month
        self.payment_past = ServicePayment.objects.create(
            booking=self.booking_past_completed,
            user=self.other_user,
            coach=self.coach_profile,
            amount=100.00,
            status='SUCCEEDED',
            paid_at=past_dt,
            transaction_id="tx_past_123"
        )

        # Create reviews to test rating stats
        from apps.coaches.services.coaches import create_coach_review
        create_coach_review(user=self.normal_user, coach_user_id=self.coach_user.id, rating=5, review_text="Great!")
        create_coach_review(user=self.other_user, coach_user_id=self.coach_user.id, rating=4, review_text="Good!")
        self.coach_profile.refresh_from_db()

        # 3. Cancelled booking
        schedule_cancelled = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 3",
            start_time=current_dt + datetime.timedelta(days=1),
            end_time=current_dt + datetime.timedelta(days=1, minutes=30)
        )
        self.booking_cancelled = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=self.service_30,
            schedule=schedule_cancelled,
            status='CANCELLED'
        )
        # Payment failed
        self.payment_failed = ServicePayment.objects.create(
            booking=self.booking_cancelled,
            user=self.normal_user,
            coach=self.coach_profile,
            amount=400.00,
            status='FAILED',
            paid_at=None,
            transaction_id="tx_failed_123"
        )

        self.earning_stats_url = reverse('coach-earning-stats')
        self.monthly_earning_url = reverse('coach-monthly-earning')

    def test_coach_earning_stats_success(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.earning_stats_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check values
        # Lifetime earning = 400.00 + 100.00 = 500.00
        self.assertEqual(response.data['lifetime_earning'], 500.00)
        # Net earning this month = 400.00
        self.assertEqual(response.data['net_earning_this_month'], 400.00)
        # Average rating = 4.5
        self.assertEqual(response.data['average_rating'], 4.5)
        # Total rating = 2
        self.assertEqual(response.data['total_rating'], 2)
        # Total minutes coached = 90
        self.assertEqual(response.data['total_minutes_coached'], 90)

    def test_coach_monthly_earning_list_success(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.monthly_earning_url, {'month': 4, 'year': 2026})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.assertEqual(response.data['month'], 4)
        self.assertEqual(response.data['month_name'], "April")
        self.assertEqual(response.data['year'], 2026)
        self.assertEqual(response.data['total_earnings'], 400.0)
        self.assertEqual(response.data['total_sessions'], 1)

        earnings = response.data['earnings']
        self.assertEqual(len(earnings), 1)

        earning_item = earnings[0]
        self.assertEqual(earning_item['client_name'], "John Doe")
        self.assertTrue(earning_item['client_avatar'].startswith("http"))
        self.assertIn("john_avatar.png", earning_item['client_avatar'])
        self.assertEqual(earning_item['session_date'], "12 April")
        self.assertEqual(earning_item['session_time_window'], "9:30AM - 10:00AM")
        self.assertEqual(earning_item['duration_formatted'], "30 Minutes")
        self.assertEqual(earning_item['amount_formatted'], "400$")
        self.assertEqual(earning_item['amount'], 400.00)

    def test_coach_monthly_earning_list_defaults_to_current_month(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.monthly_earning_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        from django.utils.timezone import now
        current_dt = now()
        self.assertEqual(response.data['month'], current_dt.month)
        self.assertEqual(response.data['year'], current_dt.year)

    def test_coach_monthly_earning_with_month_name(self):
        self.client.force_authenticate(user=self.coach_user)
        # Full month name
        response = self.client.get(self.monthly_earning_url, {'month': 'April', 'year': 2026})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['month'], 4)
        self.assertEqual(response.data['month_name'], "April")
        self.assertEqual(response.data['year'], 2026)
        self.assertEqual(response.data['total_earnings'], 400.0)

        # Abbreviated month name
        response = self.client.get(self.monthly_earning_url, {'month': 'apr', 'year': 2026})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['month'], 4)

    def test_coach_monthly_earning_with_selected_month_and_year(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.monthly_earning_url, {'selected_month': '4', 'selected_year': 2026})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['month'], 4)
        self.assertEqual(response.data['year'], 2026)
        self.assertEqual(response.data['total_earnings'], 400.0)

    def test_coach_monthly_earning_with_date_and_iso_month(self):
        self.client.force_authenticate(user=self.coach_user)
        # Using date='2026-04'
        response = self.client.get(self.monthly_earning_url, {'date': '2026-04'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['month'], 4)
        self.assertEqual(response.data['year'], 2026)
        self.assertEqual(response.data['total_earnings'], 400.0)

        # Using month='2026-04'
        response = self.client.get(self.monthly_earning_url, {'month': '2026-04'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['month'], 4)
        self.assertEqual(response.data['year'], 2026)
        self.assertEqual(response.data['total_earnings'], 400.0)

    def test_coach_monthly_earning_invalid_month_fails(self):
        self.client.force_authenticate(user=self.coach_user)
        # Month > 12
        response = self.client.get(self.monthly_earning_url, {'month': 13})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('month', response.data)

        # Invalid month name
        response = self.client.get(self.monthly_earning_url, {'month': 'invalidmonth'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('month', response.data)

    def test_unauthorized_roles_cannot_access_earning_endpoints(self):
        # 1. Unauthenticated
        response = self.client.get(self.earning_stats_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        response = self.client.get(self.monthly_earning_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # 2. Normal user
        self.client.force_authenticate(user=self.normal_user)
        response = self.client.get(self.earning_stats_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.get(self.monthly_earning_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class CoachStripeConnectAPITest(APITestCase):
    def setUp(self):
        # Create a coach user and profile
        self.coach_user = User.objects.create_user(
            email="coach_stripe@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Stripe",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )

        # Create a normal user
        self.normal_user = User.objects.create_user(
            email="normal_user@example.com",
            password="password123",
            role="user"
        )

        self.connect_stripe_url = reverse('coach-connect-stripe')
        self.profile_url = reverse('coach-profile')

    def test_unauthenticated_cannot_access_connect_stripe(self):
        response = self.client.post(self.connect_stripe_url, {})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        response = self.client.get(self.connect_stripe_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_normal_user_cannot_access_connect_stripe(self):
        self.client.force_authenticate(user=self.normal_user)
        response = self.client.post(self.connect_stripe_url, {})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.get(self.connect_stripe_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @patch('apps.coaches.services.stripe_connect.stripe')
    def test_coach_triggers_stripe_connect_creates_account_and_link(self, mock_stripe):
        self.coach_profile.location = "London, UK"
        self.coach_profile.save()

        # Mock stripe.Account.create
        mock_account = MagicMock()
        mock_account.id = "acct_test_12345"
        mock_account.details_submitted = False
        mock_account.charges_enabled = False
        mock_account.payouts_enabled = False
        mock_account.default_currency = 'gbp'
        mock_account.requirements = {}
        mock_stripe.Account.create.return_value = mock_account

        # Mock stripe.AccountLink.create
        mock_link = MagicMock()
        mock_link.url = "https://connect.stripe.com/setup/s/mock_url_123"
        mock_stripe.AccountLink.create.return_value = mock_link

        self.client.force_authenticate(user=self.coach_user)
        # Empty payload as frontend is not expected to send any values
        response = self.client.post(self.connect_stripe_url, {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['account_id'], "acct_test_12345")
        self.assertEqual(response.data['url'], "https://connect.stripe.com/setup/s/mock_url_123")
        self.assertFalse(response.data['details_submitted'])
        self.assertFalse(response.data['charges_enabled'])
        self.assertFalse(response.data['payouts_enabled'])
        self.assertEqual(response.data['status'], "pending")

        # Verify stripe.Account.create was called with country derived from location metadata ("GB")
        mock_stripe.Account.create.assert_called_once()
        create_kwargs = mock_stripe.Account.create.call_args[1]
        self.assertEqual(create_kwargs['country'], 'GB')

        # Verify stripe.AccountLink.create was called with URLs constructed using settings.FRONTEND_URL
        mock_stripe.AccountLink.create.assert_called_once()
        link_kwargs = mock_stripe.AccountLink.create.call_args[1]
        self.assertTrue(link_kwargs['refresh_url'].endswith('/coach/stripe/refresh'))
        self.assertTrue(link_kwargs['return_url'].endswith('/coach/stripe/return'))

        # Verify DB object was created
        stripe_account = CoachStripeAccount.objects.get(coach=self.coach_profile)
        self.assertEqual(stripe_account.stripe_account_id, "acct_test_12345")
        self.assertEqual(stripe_account.country, "GB")
        self.assertEqual(stripe_account.account_type, "express")

    @patch('apps.coaches.services.stripe_connect.stripe')
    def test_coach_triggers_stripe_connect_defaults_country_when_no_location(self, mock_stripe):
        self.coach_profile.location = None
        self.coach_profile.save()

        mock_account = MagicMock()
        mock_account.id = "acct_test_default_us"
        mock_account.details_submitted = False
        mock_account.charges_enabled = False
        mock_account.payouts_enabled = False
        mock_account.default_currency = 'usd'
        mock_account.requirements = {}
        mock_stripe.Account.create.return_value = mock_account

        mock_link = MagicMock()
        mock_link.url = "https://connect.stripe.com/setup/s/mock_url_us"
        mock_stripe.AccountLink.create.return_value = mock_link

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(self.connect_stripe_url, {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Defaulted to 'US'
        create_kwargs = mock_stripe.Account.create.call_args[1]
        self.assertEqual(create_kwargs['country'], 'US')

        stripe_account = CoachStripeAccount.objects.get(coach=self.coach_profile)
        self.assertEqual(stripe_account.country, "US")

    @patch('apps.coaches.services.stripe_connect.stripe')
    def test_coach_triggers_stripe_connect_reuses_existing_account(self, mock_stripe):
        # Existing DB account
        stripe_account = CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_existing_999",
            account_type="express",
            country="US"
        )

        mock_link = MagicMock()
        mock_link.url = "https://connect.stripe.com/setup/s/existing_url"
        mock_stripe.AccountLink.create.return_value = mock_link

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(self.connect_stripe_url, {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['account_id'], "acct_existing_999")
        self.assertEqual(response.data['url'], "https://connect.stripe.com/setup/s/existing_url")
        # Ensure stripe.Account.create was NOT called again
        mock_stripe.Account.create.assert_not_called()

    def test_coach_get_stripe_status_when_not_connected(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.connect_stripe_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['connected'])
        self.assertIn('detail', response.data)

    @patch('apps.coaches.services.stripe_connect.stripe')
    def test_coach_get_stripe_status_when_connected(self, mock_stripe):
        CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_connected_888",
            account_type="express",
            country="US",
            currency="usd",
            details_submitted=True,
            charges_enabled=True,
            payouts_enabled=True,
            status=CoachStripeAccount.AccountStatus.ACTIVE
        )

        mock_login = MagicMock()
        mock_login.url = "https://connect.stripe.com/express/login_mock"
        mock_stripe.Account.create_login_link.return_value = mock_login

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.connect_stripe_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['connected'])
        self.assertEqual(response.data['account_id'], "acct_connected_888")
        self.assertTrue(response.data['details_submitted'])
        self.assertTrue(response.data['charges_enabled'])
        self.assertTrue(response.data['payouts_enabled'])
        self.assertEqual(response.data['status'], "active")
        self.assertEqual(response.data['dashboard_url'], "https://connect.stripe.com/express/login_mock")

    @patch('apps.coaches.services.stripe_connect.stripe')
    def test_coach_get_stripe_status_with_sync(self, mock_stripe):
        stripe_account = CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_sync_777",
            details_submitted=False,
            charges_enabled=False,
            payouts_enabled=False,
            status=CoachStripeAccount.AccountStatus.PENDING
        )

        mock_account = MagicMock()
        mock_account.details_submitted = True
        mock_account.charges_enabled = True
        mock_account.payouts_enabled = True
        mock_account.requirements = {"currently_due": []}
        mock_stripe.Account.retrieve.return_value = mock_account

        mock_login = MagicMock()
        mock_login.url = "https://connect.stripe.com/express/sync_login"
        mock_stripe.Account.create_login_link.return_value = mock_login

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(f"{self.connect_stripe_url}?sync=true")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['connected'])
        self.assertTrue(response.data['details_submitted'])
        self.assertTrue(response.data['charges_enabled'])
        self.assertTrue(response.data['payouts_enabled'])
        self.assertEqual(response.data['status'], "active")

        stripe_account.refresh_from_db()
        self.assertTrue(stripe_account.details_submitted)
        self.assertTrue(stripe_account.charges_enabled)
        self.assertTrue(stripe_account.payouts_enabled)
        self.assertEqual(stripe_account.status, CoachStripeAccount.AccountStatus.ACTIVE)

    def test_coach_profile_includes_stripe_connected(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['stripe_connected'])

        # Now connect
        CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_prof_test",
            details_submitted=True
        )
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['stripe_connected'])

    @patch('apps.coaches.services.stripe_connect.stripe')
    def test_deleting_coach_stripe_account_model_triggers_stripe_deletion_api(self, mock_stripe):
        stripe_account = CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_delete_test_123",
            details_submitted=True
        )

        stripe_account.delete()
        mock_stripe.Account.delete.assert_called_once_with("acct_delete_test_123")

    @patch('apps.coaches.services.stripe_connect.stripe')
    def test_coach_delete_connect_stripe_endpoint(self, mock_stripe):
        CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_endpoint_del_456",
            details_submitted=True
        )

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.delete(self.connect_stripe_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(CoachStripeAccount.objects.filter(coach=self.coach_profile).exists())
        mock_stripe.Account.delete.assert_called_once_with("acct_endpoint_del_456")

    def test_coach_delete_connect_stripe_when_not_connected(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.delete(self.connect_stripe_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class CoachWalletAPITest(APITestCase):
    def setUp(self):
        self.coach_user = User.objects.create_user(
            email="coach_wallet@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Wallet Master",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )
        self.normal_user = User.objects.create_user(
            email="client_user@example.com",
            password="password123",
            role="user"
        )
        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Standard 1-on-1 Coaching",
            duration=45,
            price=Decimal('100.00')
        )
        self.schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session Schedule",
            start_time=now(),
            end_time=now() + datetime.timedelta(minutes=45)
        )
        self.booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=self.service,
            schedule=self.schedule,
            status='CONFIRMED'
        )
        self.payment = ServicePayment.objects.create(
            booking=self.booking,
            user=self.normal_user,
            coach=self.coach_profile,
            amount=Decimal('100.00'),
            currency='USD',
            payment_method='stripe',
            transaction_id="stripe_wallet_test_123",
            status='SUCCEEDED',
            paid_at=now()
        )

        self.wallet_url = reverse('coach-wallet')
        self.payout_request_url = reverse('coach-payout-request')
        self.payout_history_url = reverse('coach-payout-history')
        self.complete_booking_url = reverse('coach-complete-session', kwargs={'id': self.booking.id})

    def test_get_wallet_overview_unauthenticated_forbidden(self):
        response = self.client.get(self.wallet_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_wallet_overview_normal_user_forbidden(self):
        self.client.force_authenticate(user=self.normal_user)
        response = self.client.get(self.wallet_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_get_wallet_overview_authenticated_coach(self):
        from apps.coaches.services.wallet import credit_pending_booking_earning
        credit_pending_booking_earning(booking=self.booking, payment=self.payment)

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.wallet_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['pending_balance'], "100.00")
        self.assertEqual(response.data['withdrawable_balance'], "0.00")
        self.assertEqual(response.data['total_balance'], "100.00")
        self.assertFalse(response.data['stripe_payouts_enabled'])
        self.assertEqual(len(response.data['recent_transactions']), 1)

    def test_complete_booking_moves_funds_to_withdrawable(self):
        from apps.coaches.services.wallet import credit_pending_booking_earning
        credit_pending_booking_earning(booking=self.booking, payment=self.payment)

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(self.complete_booking_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'COMPLETED')

        wallet_resp = self.client.get(self.wallet_url)
        self.assertEqual(wallet_resp.data['pending_balance'], "0.00")
        self.assertEqual(wallet_resp.data['withdrawable_balance'], "100.00")
        self.assertEqual(wallet_resp.data['total_balance'], "100.00")

        # Verify transaction log
        wallet = self.coach_profile.wallet
        txs = wallet.transactions.all()
        self.assertEqual(txs.count(), 2)
        release_tx = txs.filter(transaction_type='SESSION_AVAILABLE_RELEASE').first()
        self.assertIsNotNone(release_tx)
        self.assertEqual(release_tx.amount, Decimal('100.00'))

    def test_payout_request_fails_without_stripe_account(self):
        from apps.coaches.services.wallet import credit_pending_booking_earning, release_booking_earning
        credit_pending_booking_earning(booking=self.booking, payment=self.payment)
        release_booking_earning(booking=self.booking)

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(self.payout_request_url, {"amount": "50.00"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.data)

    def test_payout_request_fails_if_insufficient_withdrawable_balance(self):
        CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_payout_avail_1",
            details_submitted=True,
            charges_enabled=True,
            payouts_enabled=True,
            status=CoachStripeAccount.AccountStatus.ACTIVE
        )

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(self.payout_request_url, {"amount": "50.00"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("amount", response.data)

    def test_payout_request_success_holds_withdrawable_funds(self):
        from apps.coaches.services.wallet import credit_pending_booking_earning, release_booking_earning
        credit_pending_booking_earning(booking=self.booking, payment=self.payment)
        release_booking_earning(booking=self.booking)

        CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_payout_avail_2",
            details_submitted=True,
            charges_enabled=True,
            payouts_enabled=True,
            status=CoachStripeAccount.AccountStatus.ACTIVE
        )

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(self.payout_request_url, {"amount": "60.00"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'PENDING')
        self.assertEqual(response.data['amount'], '60.00')

        # Check that remaining withdrawable balance is $40.00 ($100 - $60)
        wallet = self.coach_profile.wallet
        wallet.refresh_from_db()
        self.assertEqual(wallet.withdrawable_balance, Decimal('40.00'))

        # Check payout history
        history_resp = self.client.get(self.payout_history_url)
        self.assertEqual(history_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(history_resp.data['results']), 1)
        self.assertEqual(history_resp.data['results'][0]['amount'], '60.00')


class CoachBiddingAndFeaturedAPITest(APITestCase):
    def setUp(self):
        from django.utils import timezone
        from datetime import timedelta
        self.now = timezone.now()

        # Coach user
        self.coach_user = User.objects.create_user(
            email="coach_bidding_test@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Winner",
            rating=4.95,
            total_reviews=10,
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )

        # Another coach
        self.other_coach_user = User.objects.create_user(
            email="other_coach_bid@example.com",
            password="password123",
            role="coach"
        )
        self.other_coach_profile = CoachProfile.objects.create(
            user=self.other_coach_user,
            name="Coach RunnerUp",
            rating=4.80,
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )

        # Active Bidding Session
        self.session = BiddingSession.objects.create(
            title="Spring Featured Slots",
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=Decimal("100.00"),
            slot_2_min_price=Decimal("80.00"),
            slot_3_min_price=Decimal("60.00"),
            slot_4_min_price=Decimal("40.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=self.now - timedelta(days=1),
            bidding_end_date=self.now + timedelta(days=2),
            featured_start_date=self.now + timedelta(days=3),
            featured_end_date=self.now + timedelta(days=10)
        )
        self.slot1 = BiddingSlot.objects.create(bidding_session=self.session, slot_number=1, slot_type='BIDDING', minimum_price=Decimal("100.00"))
        self.slot2 = BiddingSlot.objects.create(bidding_session=self.session, slot_number=2, slot_type='BIDDING', minimum_price=Decimal("80.00"))
        self.slot3 = BiddingSlot.objects.create(bidding_session=self.session, slot_number=3, slot_type='BIDDING', minimum_price=Decimal("60.00"))
        self.slot4 = BiddingSlot.objects.create(bidding_session=self.session, slot_number=4, slot_type='BIDDING', minimum_price=Decimal("40.00"))
        self.slot5 = BiddingSlot.objects.create(bidding_session=self.session, slot_number=5, slot_type='LOTTERY', minimum_price=Decimal("10.00"))

        # URLs
        self.active_bidding_url = reverse('coach-active-bidding')
        self.place_bid_url = reverse('coach-place-bid')
        self.buy_lottery_url = reverse('coach-buy-lottery-tickets')
        self.verify_lottery_url = reverse('coach-verify-lottery-purchase')
        self.my_history_url = reverse('coach-bidding-history')
        self.featured_coaches_url = reverse('featured-coaches')

    def test_get_active_bidding_session(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.active_bidding_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(self.session.id))
        self.assertEqual(len(response.data['slots']), 5)
        self.assertEqual(response.data['slot_1_min_price'], "100.00")
        self.assertEqual(response.data['ticket_price'], "10.00")

    def test_coach_place_and_update_bid_on_slot(self):
        self.client.force_authenticate(user=self.coach_user)

        # 1. Bid below min price should fail
        payload_fail = {"slot": 1, "amount": "50.00"}
        resp_fail = self.client.post(self.place_bid_url, payload_fail, format='json')
        self.assertEqual(resp_fail.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("amount", resp_fail.data)

        # 2. Bid on slot 5 (lottery) should fail
        payload_lottery = {"slot": 5, "amount": "150.00"}
        resp_lottery = self.client.post(self.place_bid_url, payload_lottery, format='json')
        self.assertEqual(resp_lottery.status_code, status.HTTP_400_BAD_REQUEST)

        # 3. Valid bid on slot 1
        payload_valid = {"slot": 1, "amount": "150.00"}
        resp_valid = self.client.post(self.place_bid_url, payload_valid, format='json')
        self.assertEqual(resp_valid.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_valid.data['bid']['amount'], "150.00")
        self.assertEqual(resp_valid.data['bid']['status'], "ACTIVE")

        # 4. Update existing bid to $200.00
        payload_update = {"slot": 1, "amount": "200.00"}
        resp_update = self.client.post(self.place_bid_url, payload_update, format='json')
        self.assertEqual(resp_update.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_update.data['bid']['amount'], "200.00")

        # Verify only 1 bid record in DB for this coach on slot 1
        bids_count = CoachBid.objects.filter(bidding_session=self.session, slot=self.slot1, coach=self.coach_profile).count()
        self.assertEqual(bids_count, 1)

    def test_coach_buy_and_verify_lottery_tickets(self):
        self.client.force_authenticate(user=self.coach_user)

        # 1. Buy 3 tickets
        buy_payload = {"ticket_count": 3}
        resp_buy = self.client.post(self.buy_lottery_url, buy_payload, format='json')
        self.assertEqual(resp_buy.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_buy.data['quantity'], 3)
        self.assertEqual(resp_buy.data['total_amount'], "30.00")
        purchase_id = resp_buy.data['purchase_id']

        # 2. Verify / fulfill purchase
        verify_payload = {"purchase_id": purchase_id}
        resp_verify = self.client.post(self.verify_lottery_url, verify_payload, format='json')
        self.assertEqual(resp_verify.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_verify.data['status'], "SUCCEEDED")

        # Check DB tickets created
        tickets = BiddingLotteryTicket.objects.filter(coach=self.coach_profile, bidding_session=self.session)
        self.assertEqual(tickets.count(), 3)

    def test_coach_bidding_history(self):
        self.client.force_authenticate(user=self.coach_user)

        # Place a bid
        CoachBid.objects.create(
            bidding_session=self.session,
            slot=self.slot2,
            coach=self.coach_profile,
            amount=Decimal("95.00")
        )

        response = self.client.get(self.my_history_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_bids'], 1)
        self.assertEqual(response.data['bids'][0]['amount'], "95.00")

    def test_get_featured_coaches(self):
        from datetime import timedelta
        # Create finalized session where featured window is active now
        featured_session = BiddingSession.objects.create(
            title="Active Featured Week",
            status=BiddingSession.SessionStatus.CLOSED,
            slot_1_min_price=Decimal("100.00"),
            slot_2_min_price=Decimal("80.00"),
            slot_3_min_price=Decimal("60.00"),
            slot_4_min_price=Decimal("40.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=self.now - timedelta(days=5),
            bidding_end_date=self.now - timedelta(days=2),
            featured_start_date=self.now - timedelta(days=1),
            featured_end_date=self.now + timedelta(days=6),
            is_finalized=True,
            finalized_at=self.now - timedelta(days=2)
        )
        BiddingSlot.objects.create(
            bidding_session=featured_session,
            slot_number=1,
            slot_type='BIDDING',
            minimum_price=Decimal("100.00"),
            winning_coach=self.coach_profile,
            winning_bid_amount=Decimal("150.00")
        )
        BiddingSlot.objects.create(
            bidding_session=featured_session,
            slot_number=2,
            slot_type='BIDDING',
            minimum_price=Decimal("80.00"),
            winning_coach=self.other_coach_profile,
            winning_bid_amount=Decimal("120.00")
        )
        for i in range(3, 6):
            BiddingSlot.objects.create(
                bidding_session=featured_session,
                slot_number=i,
                slot_type='BIDDING' if i < 5 else 'LOTTERY',
                minimum_price=Decimal("50.00")
            )

        # Unauthenticated / public request
        response = self.client.get(self.featured_coaches_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_featured_active'])
        self.assertEqual(len(response.data['featured_coaches']), 5)
        self.assertEqual(response.data['featured_coaches'][0]['coach']['name'], "Coach Winner")
        self.assertEqual(response.data['featured_coaches'][1]['coach']['name'], "Coach RunnerUp")


class JoinBookingSessionAPITest(APITestCase):
    def setUp(self):
        # Create users
        self.coach_user = User.objects.create_user(
            email="coach_agora@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Agora",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )
        self.client_user = User.objects.create_user(
            email="client_agora@example.com",
            password="password123",
            role="user"
        )
        self.unrelated_user = User.objects.create_user(
            email="unrelated@example.com",
            password="password123",
            role="user"
        )

        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Agora Coaching Session",
            duration=30,
            price=Decimal("100.00"),
            is_active=True
        )

        now_dt = now()
        # Session starting 3 minutes in the future (within 5-minute pre-session join window)
        self.schedule_active = Schedule.objects.create(
            coach=self.coach_profile,
            title="Active Session Schedule",
            start_time=now_dt + datetime.timedelta(minutes=3),
            end_time=now_dt + datetime.timedelta(minutes=33),
            recurring=False
        )
        self.booking_active = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule_active,
            status='CONFIRMED'
        )

        # Future session starting in 30 minutes (outside 5-minute pre-session join window)
        self.schedule_future = Schedule.objects.create(
            coach=self.coach_profile,
            title="Future Session Schedule",
            start_time=now_dt + datetime.timedelta(minutes=30),
            end_time=now_dt + datetime.timedelta(minutes=60),
            recurring=False
        )
        self.booking_future = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule_future,
            status='CONFIRMED'
        )

        # Past session ended 10 minutes ago
        self.schedule_past = Schedule.objects.create(
            coach=self.coach_profile,
            title="Past Session Schedule",
            start_time=now_dt - datetime.timedelta(minutes=40),
            end_time=now_dt - datetime.timedelta(minutes=10),
            recurring=False
        )
        self.booking_past = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule_past,
            status='CONFIRMED'
        )

        # Cancelled session
        self.booking_cancelled = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule_active,
            status='CANCELLED'
        )

        # Completed session
        self.booking_completed = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule_active,
            status='COMPLETED'
        )

    def test_unauthenticated_cannot_join_session(self):
        url = reverse('coach-join-session', kwargs={'id': self.booking_active.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_client_user_can_join_session_within_5_min_window(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('coach-join-session', kwargs={'id': self.booking_active.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['session_id'], str(self.booking_active.id))
        self.assertEqual(response.data['channel_name'], f"session_{self.booking_active.id}")
        self.assertTrue(bool(response.data['token']))
        self.assertFalse(response.data['is_coach'])
        self.assertEqual(response.data['participant_role'], 'user')
        self.assertEqual(response.data['role'], 'publisher')
        self.assertTrue(response.data['uid'] > 0)
        self.assertEqual(response.data['account'], str(self.client_user.id))
        self.assertIn('agora_app_id', response.data)
        self.assertIn('session_start_time', response.data)
        self.assertIn('session_end_time', response.data)
        self.assertIn('token_expires_at', response.data)

    def test_coach_can_join_session(self):
        self.client.force_authenticate(user=self.coach_user)
        url = reverse('coach-join-session', kwargs={'id': self.booking_active.id})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['session_id'], str(self.booking_active.id))
        self.assertTrue(response.data['is_coach'])
        self.assertEqual(response.data['participant_role'], 'coach')
        self.assertEqual(response.data['account'], str(self.coach_user.id))

    def test_join_session_with_custom_uid(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('coach-join-session', kwargs={'id': self.booking_active.id})
        response = self.client.post(url, data={'uid': 998877})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['uid'], 998877)
        self.assertEqual(response.data['session_id'], str(self.booking_active.id))

    def test_user_join_session_via_user_url(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('user-join-session', kwargs={'id': self.booking_active.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['session_id'], str(self.booking_active.id))

    def test_cannot_join_too_early(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('coach-join-session', kwargs={'id': self.booking_future.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("5 minutes before", str(response.data))
        self.assertIn('can_join_at', response.data)
        self.assertIn('starts_in_seconds', response.data)

    def test_cannot_join_after_session_ended(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('coach-join-session', kwargs={'id': self.booking_past.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already ended", str(response.data))

    def test_unrelated_user_cannot_join(self):
        self.client.force_authenticate(user=self.unrelated_user)
        url = reverse('coach-join-session', kwargs={'id': self.booking_active.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cannot_join_cancelled_session(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('coach-join-session', kwargs={'id': self.booking_cancelled.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cancelled", str(response.data))

    def test_cannot_join_completed_session(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('coach-join-session', kwargs={'id': self.booking_completed.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("completed", str(response.data))

    def test_join_non_existent_session_returns_404(self):
        self.client.force_authenticate(user=self.client_user)
        import uuid
        url = reverse('coach-join-session', kwargs={'id': uuid.uuid4()})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


from apps.coaches.models import CoachColdMessageCredit, ColdMessageCreditTransaction
from apps.coaches.services.credit import (
    add_cold_message_credits,
    deduct_cold_message_credits,
    get_or_create_coach_cold_message_credit
)

class CoachColdMessageCreditTests(APITestCase):
    def setUp(self):
        self.coach_user = User.objects.create_user(
            email="coach_credit_test@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Test Credit Coach",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )
        self.regular_user = User.objects.create_user(
            email="regular_client@example.com",
            password="Password@123",
            role=User.Roles.USER
        )

        self.credit_url = reverse('coach-cold-message-credits')
        self.credit_balance_alt_url = reverse('coach-credit-balance')

    def test_get_credit_balance_initial_zero(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.credit_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['balance'], 0)
        self.assertEqual(response.data['cold_message_credits'], 0)
        self.assertEqual(response.data['coach_id'], str(self.coach_profile.id))

    def test_get_credit_balance_with_credits(self):
        add_cold_message_credits(
            coach_profile=self.coach_profile,
            amount=50,
            transaction_type=ColdMessageCreditTransaction.TransactionType.SUBSCRIPTION_GRANT,
            description="Granted from Monthly Plan"
        )

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.credit_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['balance'], 50)
        self.assertEqual(response.data['cold_message_credits'], 50)

    def test_credit_balance_alt_url(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.credit_balance_alt_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_deduct_credits_and_transaction_recording(self):
        add_cold_message_credits(
            coach_profile=self.coach_profile,
            amount=10,
            transaction_type=ColdMessageCreditTransaction.TransactionType.MANUAL_PURCHASE
        )

        deduct_cold_message_credits(
            coach_profile=self.coach_profile,
            amount=3,
            description="Cold message sent to lead"
        )

        credit_obj = get_or_create_coach_cold_message_credit(self.coach_profile)
        self.assertEqual(credit_obj.balance, 7)

        transactions = list(credit_obj.transactions.order_by('created_at'))
        self.assertEqual(len(transactions), 2)
        self.assertEqual(transactions[0].amount, 10)
        self.assertEqual(transactions[0].balance_after, 10)
        self.assertEqual(transactions[1].amount, -3)
        self.assertEqual(transactions[1].balance_after, 7)

    def test_deduct_insufficient_credits_raises_error(self):
        from rest_framework.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            deduct_cold_message_credits(
                coach_profile=self.coach_profile,
                amount=5
            )

    def test_unauthenticated_access_denied(self):
        response = self.client.get(self.credit_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_coach_access_forbidden(self):
        self.client.force_authenticate(user=self.regular_user)
        response = self.client.get(self.credit_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class CoachFollowUpTests(APITestCase):
    def setUp(self):
        self.coach_user = User.objects.create_user(
            email='followup_coach@example.com',
            password='testpassword123',
            role=User.Roles.COACH
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name='Followup Coach',
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )
        self.regular_user = User.objects.create_user(
            email='followup_user@example.com',
            password='testpassword123',
            role=User.Roles.USER
        )
        self.list_create_url = reverse('coach-follow-up-list-create')
        self.options_url = reverse('coach-follow-up-options')

    def test_create_single_follow_up(self):
        self.client.force_authenticate(user=self.coach_user)
        payload = {
            "frequency": "30_days",
            "message": "Hey there! It's been 30 days since our last session. How are your goals progressing?",
            "is_active": True
        }
        response = self.client.post(self.list_create_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['frequency'], "30_days")
        self.assertEqual(response.data['frequency_display'], "30 Days")
        self.assertEqual(response.data['days_interval'], 30)
        self.assertEqual(response.data['message'], payload['message'])
        self.assertTrue(response.data['is_active'])

        from apps.coaches.models import CoachFollowUp
        follow_up = CoachFollowUp.objects.filter(coach=self.coach_profile, frequency='30_days').first()
        self.assertIsNotNone(follow_up)
        self.assertEqual(follow_up.message, payload['message'])

    def test_create_follow_up_normalized_frequency(self):
        self.client.force_authenticate(user=self.coach_user)
        payload = {
            "frequency": "7 Days",
            "message": "One week check in!"
        }
        response = self.client.post(self.list_create_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['frequency'], "7_days")
        self.assertEqual(response.data['days_interval'], 7)

    def test_create_bulk_follow_ups(self):
        self.client.force_authenticate(user=self.coach_user)
        payload = {
            "frequencies": ["30_days", "60_days", "90_days"],
            "message": "Automated milestone follow-up message.",
            "is_active": True
        }
        response = self.client.post(self.list_create_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsInstance(response.data, list)
        self.assertEqual(len(response.data), 3)

        from apps.coaches.models import CoachFollowUp
        count = CoachFollowUp.objects.filter(coach=self.coach_profile).count()
        self.assertEqual(count, 3)

    def test_upsert_existing_follow_up(self):
        self.client.force_authenticate(user=self.coach_user)
        payload_1 = {
            "frequency": "30_days",
            "message": "Original 30 day message."
        }
        resp1 = self.client.post(self.list_create_url, payload_1, format='json')
        self.assertEqual(resp1.status_code, status.HTTP_201_CREATED)
        follow_up_id = resp1.data['id']

        payload_2 = {
            "frequency": "30_days",
            "message": "Updated 30 day message."
        }
        resp2 = self.client.post(self.list_create_url, payload_2, format='json')
        self.assertEqual(resp2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp2.data['id'], follow_up_id)
        self.assertEqual(resp2.data['message'], "Updated 30 day message.")

        from apps.coaches.models import CoachFollowUp
        count = CoachFollowUp.objects.filter(coach=self.coach_profile, frequency='30_days').count()
        self.assertEqual(count, 1)

    def test_list_and_filter_follow_ups(self):
        from apps.coaches.models import CoachFollowUp
        CoachFollowUp.objects.create(
            coach=self.coach_profile,
            frequency='7_days',
            message='7 day note'
        )
        CoachFollowUp.objects.create(
            coach=self.coach_profile,
            frequency='30_days',
            message='30 day note'
        )

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.list_create_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

        # Filter by frequency
        response_filtered = self.client.get(f"{self.list_create_url}?frequency=30_days")
        self.assertEqual(response_filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response_filtered.data), 1)
        self.assertEqual(response_filtered.data[0]['frequency'], '30_days')

    def test_get_follow_up_options(self):
        from apps.coaches.models import CoachFollowUp
        CoachFollowUp.objects.create(
            coach=self.coach_profile,
            frequency='30_days',
            message='Existing 30 day message'
        )

        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.options_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data, list)
        self.assertEqual(len(response.data), 7)

        option_30 = next((opt for opt in response.data if opt['value'] == '30_days'), None)
        self.assertIsNotNone(option_30)
        assert option_30 is not None
        self.assertTrue(option_30['is_configured'])
        self.assertEqual(option_30['configured_follow_up']['message'], 'Existing 30 day message')

        option_7 = next((opt for opt in response.data if opt['value'] == '7_days'), None)
        self.assertIsNotNone(option_7)
        assert option_7 is not None
        self.assertFalse(option_7['is_configured'])

    def test_patch_and_delete_follow_up(self):
        from apps.coaches.models import CoachFollowUp
        fu = CoachFollowUp.objects.create(
            coach=self.coach_profile,
            frequency='6_months',
            message='Initial 6 month text',
            is_active=True
        )
        detail_url = reverse('coach-follow-up-detail', kwargs={'id': fu.id})

        self.client.force_authenticate(user=self.coach_user)
        patch_resp = self.client.patch(detail_url, {"message": "Brand new text", "is_active": False}, format='json')
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data['message'], "Brand new text")
        self.assertFalse(patch_resp.data['is_active'])

        del_resp = self.client.delete(detail_url)
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CoachFollowUp.objects.filter(id=fu.id).exists())

    def test_invalid_frequency_validation_error(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(self.list_create_url, {
            "frequency": "200_years",
            "message": "Invalid freq text"
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_custom_day_follow_up(self):
        """Coaches can set any day count (not only 7/30/60 presets)."""
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(self.list_create_url, {
            "days": 2,
            "message": "Checking in after 2 days."
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['frequency'], '2_days')
        self.assertEqual(response.data['days_interval'], 2)
        self.assertEqual(response.data['frequency_display'], '2 Days')

        response_one = self.client.post(self.list_create_url, {
            "frequency": "1",
            "message": "Next-day check-in."
        }, format='json')
        self.assertEqual(response_one.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response_one.data['frequency'], '1_days')
        self.assertEqual(response_one.data['days_interval'], 1)

    def test_empty_message_validation_error(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(self.list_create_url, {
            "frequency": "30_days",
            "message": "   "
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unauthenticated_forbidden(self):
        response = self.client.get(self.list_create_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_coach_forbidden(self):
        self.client.force_authenticate(user=self.regular_user)
        response = self.client.get(self.list_create_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class CoachVerificationEnforcementTests(APITestCase):
    def setUp(self):
        # 1. Unverified Coach
        self.unverified_coach_user = User.objects.create_user(
            email="unverified_coach@example.com",
            password="password123",
            role=User.Roles.COACH
        )
        self.unverified_profile = CoachProfile.objects.create(
            user=self.unverified_coach_user,
            name="Unverified Coach",
            verified=False,
            status=CoachProfile.CoachStatus.PENDING
        )
        self.unverified_service = Service.objects.create(
            coach=self.unverified_profile,
            title="Introductory Session",
            duration=30,
            price=Decimal("45.00"),
            is_active=True
        )

        # 2. Verified Coach
        self.verified_coach_user = User.objects.create_user(
            email="verified_coach@example.com",
            password="password123",
            role=User.Roles.COACH
        )
        self.verified_profile = CoachProfile.objects.create(
            user=self.verified_coach_user,
            name="Verified Coach",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )

        # 3. Regular Client User
        self.client_user = User.objects.create_user(
            email="client_tester@example.com",
            password="password123",
            role=User.Roles.USER
        )

        # 4. Active Bidding Session
        now_dt = now()
        self.session = BiddingSession.objects.create(
            title="Spring Featured Slots",
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=Decimal("100.00"),
            slot_2_min_price=Decimal("80.00"),
            slot_3_min_price=Decimal("60.00"),
            slot_4_min_price=Decimal("40.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=now_dt - datetime.timedelta(days=1),
            bidding_end_date=now_dt + datetime.timedelta(days=2),
            featured_start_date=now_dt + datetime.timedelta(days=3),
            featured_end_date=now_dt + datetime.timedelta(days=10)
        )
        self.slot1 = BiddingSlot.objects.create(bidding_session=self.session, slot_number=1, slot_type='BIDDING', minimum_price=Decimal("100.00"))

    def test_unverified_coach_cannot_manage_availabilities(self):
        self.client.force_authenticate(user=self.unverified_coach_user)
        response = self.client.post(reverse('coach-availability-list'), {
            "day_of_week": "MONDAY",
            "start_time": "09:00:00",
            "end_time": "12:00:00"
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unverified_coach_cannot_manage_unavailabilities(self):
        self.client.force_authenticate(user=self.unverified_coach_user)
        response = self.client.post(reverse('coach-unavailability-list'), {
            "start_date": "2026-05-01",
            "end_date": "2026-05-02"
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unverified_coach_cannot_bulk_update_services(self):
        self.client.force_authenticate(user=self.unverified_coach_user)
        response = self.client.post(reverse('coach-service-bulk'), {
            "services": [{"title": "New", "duration": 30, "price": "50.00"}]
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unverified_coach_cannot_bid_on_slots(self):
        self.client.force_authenticate(user=self.unverified_coach_user)
        response = self.client.post(reverse('coach-place-bid'), {
            "session_id": str(self.session.id),
            "slot_number": 1,
            "bid_amount": "150.00"
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unverified_coach_cannot_buy_lottery_tickets(self):
        self.client.force_authenticate(user=self.unverified_coach_user)
        response = self.client.post(reverse('coach-buy-lottery-tickets'), {
            "session_id": str(self.session.id),
            "quantity": 1
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unverified_coach_cannot_request_payout(self):
        self.client.force_authenticate(user=self.unverified_coach_user)
        response = self.client.post(reverse('coach-payout-request'), {
            "amount": "50.00"
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unverified_coach_cannot_connect_stripe(self):
        self.client.force_authenticate(user=self.unverified_coach_user)
        response = self.client.post(reverse('coach-connect-stripe'), {})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unverified_coach_profile_detail_hidden_from_others(self):
        self.client.force_authenticate(user=self.client_user)
        response = self.client.get(reverse('coach-profile-detail', kwargs={'id': self.unverified_coach_user.id}))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        # Unverified coach can view own profile
        self.client.force_authenticate(user=self.unverified_coach_user)
        response = self.client.get(reverse('coach-profile-detail', kwargs={'id': self.unverified_coach_user.id}))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_unverified_coach_excluded_from_public_coach_list(self):
        self.client.force_authenticate(user=self.client_user)
        response = self.client.get(reverse('coach-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = [c['id'] for c in response.data['results']]
        self.assertNotIn(str(self.unverified_coach_user.id), returned_ids)
        self.assertIn(str(self.verified_coach_user.id), returned_ids)

    def test_unverified_coach_cannot_be_booked(self):
        self.client.force_authenticate(user=self.client_user)
        response = self.client.post(reverse('book-service'), {
            "service_id": str(self.unverified_service.id),
            "date": (now().date() + datetime.timedelta(days=7)).strftime('%Y-%m-%d'),
            "start_time": "10:00:00"
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("verified and approved", str(response.data))


class CoachInactiveStatusTests(APITestCase):
    def setUp(self):
        self.coach_user = User.objects.create_user(
            email="coach_inactive_test@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Inactive Test",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )

        self.normal_user = User.objects.create_user(
            email="user_inactive_test@example.com",
            password="Password@123",
            role=User.Roles.USER
        )

        self.status_toggle_url = reverse('coach-profile-status')
        self.coach_list_url = reverse('coach-list')
        self.coach_detail_url = reverse('coach-profile-detail', kwargs={'id': self.coach_user.id})

    def test_coach_can_deactivate_and_reactivate_account(self):
        # 1. Coach deactivates account
        self.client.force_authenticate(user=self.coach_user)
        resp = self.client.post(self.status_toggle_url, {"action": "inactive"}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['status'], CoachProfile.CoachStatus.INACTIVE)
        self.assertFalse(resp.data['is_active'])

        self.coach_profile.refresh_from_db()
        self.assertEqual(self.coach_profile.status, CoachProfile.CoachStatus.INACTIVE)

        # 2. Coach can still log in and view their own profile
        self.client.force_authenticate(user=self.coach_user)
        own_profile_resp = self.client.get(reverse('coach-profile'))
        self.assertEqual(own_profile_resp.status_code, status.HTTP_200_OK)

        own_detail_resp = self.client.get(self.coach_detail_url)
        self.assertEqual(own_detail_resp.status_code, status.HTTP_200_OK)

        # 3. Other users CANNOT see inactive coach in list view
        self.client.force_authenticate(user=self.normal_user)
        list_resp = self.client.get(self.coach_list_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        returned_ids = [c['id'] for c in list_resp.data['results']]
        self.assertNotIn(str(self.coach_user.id), returned_ids)

        # 4. Other users CANNOT see inactive coach in details view (404)
        detail_resp = self.client.get(self.coach_detail_url)
        self.assertEqual(detail_resp.status_code, status.HTTP_404_NOT_FOUND)

        # 5. No one can send messages to the inactive coach
        from apps.chat.services.chat import get_or_create_direct_conversation
        conv = get_or_create_direct_conversation(self.normal_user, self.coach_user)
        msg_resp = self.client.post(f"/api/v1/chat/conversations/{conv.id}/messages/", {"message": "Hello coach!"}, format='json')
        self.assertEqual(msg_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("inactive coach", str(msg_resp.data).lower())

        # 6. No one can call the inactive coach
        from apps.chat.services.call import initiate_call
        from rest_framework.exceptions import ValidationError
        with self.assertRaises(ValidationError) as ctx:
            initiate_call(caller=self.normal_user, receiver_id=self.coach_user.id, call_type="AUDIO")
        self.assertIn("inactive coach", str(ctx.exception).lower())

        # 7. Inactive coach cannot place bids in bidding session
        self.client.force_authenticate(user=self.coach_user)
        bid_resp = self.client.post(reverse('coach-place-bid'), {
            "slot": 1,
            "amount": "300.00"
        }, format='json')
        self.assertEqual(bid_resp.status_code, status.HTTP_403_FORBIDDEN)

        # 8. Coach reactivates account
        resp_reactivate = self.client.post(self.status_toggle_url, {"action": "active"}, format='json')
        self.assertEqual(resp_reactivate.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_reactivate.data['status'], CoachProfile.CoachStatus.APPROVED)
        self.assertTrue(resp_reactivate.data['is_active'])

        self.coach_profile.refresh_from_db()
        self.assertEqual(self.coach_profile.status, CoachProfile.CoachStatus.APPROVED)

        # 9. After reactivation, other user CAN see coach in list and details view
        self.client.force_authenticate(user=self.normal_user)
        list_resp_after = self.client.get(self.coach_list_url)
        returned_ids_after = [c['id'] for c in list_resp_after.data['results']]
        self.assertIn(str(self.coach_user.id), returned_ids_after)

        detail_resp_after = self.client.get(self.coach_detail_url)
        self.assertEqual(detail_resp_after.status_code, status.HTTP_200_OK)


class CoachRescheduleAPITest(APITestCase):
    def setUp(self):
        self.coach_user = User.objects.create_user(
            email="coach_manage_reschedule@example.com",
            password="testpassword123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Sarah",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )
        self.other_coach_user = User.objects.create_user(
            email="other_coach_manage@example.com",
            password="testpassword123",
            role="coach"
        )
        self.other_coach_profile = CoachProfile.objects.create(
            user=self.other_coach_user,
            name="Other Coach",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )
        self.client_user = User.objects.create_user(
            email="client_for_reschedule@example.com",
            password="testpassword123",
            role="user"
        )

        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Mindset Mentorship",
            duration=45,
            price=Decimal("150.00"),
            is_active=True
        )

        from apps.coaches.models import Availability
        days = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY']
        from datetime import time
        for d in days:
            Availability.objects.create(
                coach=self.coach_profile,
                day_of_week=d,
                start_time=time(8, 0),
                end_time=time(20, 0)
            )

        self.now_dt = now().replace(minute=0, second=0, microsecond=0)
        self.schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Upcoming Session",
            start_time=self.now_dt + datetime.timedelta(days=2, hours=2),
            end_time=self.now_dt + datetime.timedelta(days=2, hours=2, minutes=45)
        )
        self.booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule,
            status='CONFIRMED'
        )

        from apps.coaches.services.reschedule import create_reschedule_request
        self.target_date = (self.now_dt + datetime.timedelta(days=3)).date()
        self.target_time = time(10, 0)
        self.reschedule_req = create_reschedule_request(
            user=self.client_user,
            booking_id=self.booking.id,
            selected_date=self.target_date,
            start_time=self.target_time,
            reason="Work schedule conflict"
        )

    def test_coach_can_list_reschedule_requests(self):
        self.client.force_authenticate(user=self.coach_user)
        url = reverse('coach-reschedule-requests-list')
        response = self.client.get(url, {'status': 'PENDING'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data['results']
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], str(self.reschedule_req.id))
        self.assertEqual(results[0]['reason'], "Work schedule conflict")
        self.assertEqual(results[0]['client']['email'], self.client_user.email)

    def test_other_coach_cannot_see_different_coach_requests(self):
        self.client.force_authenticate(user=self.other_coach_user)
        url = reverse('coach-reschedule-requests-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)

    def test_coach_can_accept_reschedule_request(self):
        self.client.force_authenticate(user=self.coach_user)
        accept_url = reverse('coach-accept-reschedule', kwargs={'id': self.reschedule_req.id})
        response = self.client.post(accept_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'ACCEPTED')

        # Verify DB state
        self.reschedule_req.refresh_from_db()
        self.assertEqual(self.reschedule_req.status, 'ACCEPTED')
        self.assertIsNotNone(self.reschedule_req.responded_at)

        # Verify schedule was updated to requested times
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.start_time, self.reschedule_req.desired_start_time)
        self.assertEqual(self.schedule.end_time, self.reschedule_req.desired_end_time)

        # Verify notification created for client
        from apps.main.models import Notification
        notif = Notification.objects.filter(user=self.client_user, type='SESSION_RESCHEDULE_ACCEPTED').first()
        self.assertIsNotNone(notif)
        self.assertIn("accepted your reschedule request", notif.body)

    def test_coach_can_reject_reschedule_request(self):
        self.client.force_authenticate(user=self.coach_user)
        original_start = self.schedule.start_time
        original_end = self.schedule.end_time

        reject_url = reverse('coach-reject-reschedule', kwargs={'id': self.reschedule_req.id})
        response = self.client.post(reject_url, {'reason': 'Fully booked with personal events'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'REJECTED')
        self.assertEqual(response.data['reject_reason'], 'Fully booked with personal events')

        # Verify DB state
        self.reschedule_req.refresh_from_db()
        self.assertEqual(self.reschedule_req.status, 'REJECTED')
        self.assertEqual(self.reschedule_req.reject_reason, 'Fully booked with personal events')

        # Verify schedule was NOT changed
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.start_time, original_start)
        self.assertEqual(self.schedule.end_time, original_end)

        # Verify notification created for client
        from apps.main.models import Notification
        notif = Notification.objects.filter(user=self.client_user, type='SESSION_RESCHEDULE_REJECTED').first()
        self.assertIsNotNone(notif)
        self.assertIn("Fully booked with personal events", notif.body)

    def test_cannot_accept_already_handled_request(self):
        self.client.force_authenticate(user=self.coach_user)
        accept_url = reverse('coach-accept-reschedule', kwargs={'id': self.reschedule_req.id})
        res1 = self.client.post(accept_url)
        self.assertEqual(res1.status_code, status.HTTP_200_OK)

        # Second accept
        res2 = self.client.post(accept_url)
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_non_coach_forbidden(self):
        self.client.force_authenticate(user=self.client_user)
        accept_url = reverse('coach-accept-reschedule', kwargs={'id': self.reschedule_req.id})
        response = self.client.post(accept_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_coach_can_request_reschedule_and_user_approves_or_declines(self):
        from apps.coaches.models import Availability
        from apps.main.models import Notification

        # Clear initial client-initiated request so coach can submit a fresh one
        self.reschedule_req.status = BookingRescheduleRequest.RescheduleStatus.CANCELLED  # type: ignore[assignment]
        self.reschedule_req.save(update_fields=['status'])

        target_dt = now() + datetime.timedelta(days=4)
        Availability.objects.get_or_create(
            coach=self.coach_profile,
            day_of_week=target_dt.strftime('%A').upper(),
            defaults={'start_time': datetime.time(9, 0), 'end_time': datetime.time(18, 0)},
        )

        # 1. Coach sends reschedule request -> status PENDING, original schedule unchanged
        original_start = self.schedule.start_time
        self.client.force_authenticate(user=self.coach_user)
        coach_req_url = reverse('coach-reschedule-session', kwargs={'id': self.booking.id})
        req_resp = self.client.post(coach_req_url, {
            'date': target_dt.date().strftime('%Y-%m-%d'),
            'start_time': '11:00:00',
            'reason': 'Emergency travel conflict',
        })
        self.assertEqual(req_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(req_resp.data['status'], 'PENDING')
        self.assertEqual(req_resp.data['requested_by_role'], 'coach')
        self.assertEqual(req_resp.data['direction'], 'outgoing')

        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.start_time, original_start)

        req_id = req_resp.data['id']

        # 2. Coach CANNOT self-approve their own reschedule request
        self_accept_url = reverse('coach-accept-reschedule', kwargs={'id': req_id})
        self.assertEqual(self.client.post(self_accept_url).status_code, status.HTTP_403_FORBIDDEN)

        # 3. Coach list ?direction=incoming excludes outgoing, ?direction=outgoing includes it
        incoming_resp = self.client.get(reverse('coach-reschedule-requests-list'), {'status': 'PENDING', 'direction': 'incoming'})
        self.assertEqual(len(incoming_resp.data['results']), 0)
        outgoing_resp = self.client.get(reverse('coach-reschedule-requests-list'), {'status': 'PENDING', 'direction': 'outgoing'})
        self.assertEqual(len(outgoing_resp.data['results']), 1)

        # 4. User sees incoming request and approves it -> schedule moves to 11:00 & coach notified
        self.client.force_authenticate(user=self.client_user)
        user_list = self.client.get(reverse('user-reschedule-requests-list'), {'status': 'PENDING', 'direction': 'incoming'})
        self.assertEqual(len(user_list.data['results']), 1)
        self.assertEqual(user_list.data['results'][0]['id'], req_id)
        self.assertEqual(user_list.data['results'][0]['direction'], 'incoming')

        user_accept_url = reverse('user-accept-reschedule-request', kwargs={'id': req_id})
        accept_resp = self.client.post(user_accept_url)
        self.assertEqual(accept_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(accept_resp.data['status'], 'ACCEPTED')

        self.schedule.refresh_from_db()
        self.assertNotEqual(self.schedule.start_time, original_start)
        self.assertTrue(
            Notification.objects.filter(user=self.coach_user, type='SESSION_RESCHEDULE_ACCEPTED').exists()
        )

        # 5. Coach requests another time, user declines -> original schedule preserved
        target_dt2 = now() + datetime.timedelta(days=5)
        Availability.objects.get_or_create(
            coach=self.coach_profile,
            day_of_week=target_dt2.strftime('%A').upper(),
            defaults={'start_time': datetime.time(9, 0), 'end_time': datetime.time(18, 0)},
        )
        self.client.force_authenticate(user=self.coach_user)
        req_resp2 = self.client.post(coach_req_url, {
            'date': target_dt2.date().strftime('%Y-%m-%d'),
            'start_time': '15:00:00',
            'reason': 'Doctor appointment',
        })
        self.assertEqual(req_resp2.status_code, status.HTTP_201_CREATED)
        req_id2 = req_resp2.data['id']

        prev_start = self.schedule.start_time
        self.client.force_authenticate(user=self.client_user)
        user_reject_url = reverse('user-reject-reschedule-request', kwargs={'id': req_id2})
        reject_resp = self.client.post(user_reject_url, {'reason': 'Time does not work'})
        self.assertEqual(reject_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(reject_resp.data['status'], 'REJECTED')
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.start_time, prev_start)
        self.assertTrue(
            Notification.objects.filter(user=self.coach_user, type='SESSION_RESCHEDULE_REJECTED').exists()
        )

        # 6. Coach can cancel their own pending request
        req_resp3 = None
        self.client.force_authenticate(user=self.coach_user)
        req_resp3 = self.client.post(coach_req_url, {
            'date': target_dt2.date().strftime('%Y-%m-%d'),
            'start_time': '16:00:00',
        })
        self.assertEqual(req_resp3.status_code, status.HTTP_201_CREATED)
        cancel_url = reverse('coach-cancel-reschedule', kwargs={'id': req_resp3.data['id']})
        cancel_resp = self.client.post(cancel_url)
        self.assertEqual(cancel_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_resp.data['status'], 'CANCELLED')


class CoachCreditPackPurchaseAPITest(APITestCase):
    def setUp(self):
        self.coach_user = User.objects.create_user(
            email="credit_coach@example.com",
            password="password123",
            role="coach",
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Credit Coach",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED,
        )
        self.seeker_user = User.objects.create_user(
            email="credit_seeker@example.com",
            password="password123",
            role="user",
        )

    def test_non_coach_cannot_access_credit_packs(self):
        self.client.force_authenticate(user=self.seeker_user)
        res = self.client.get(reverse('coach-credit-packs'))
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    @patch('stripe.PaymentIntent.retrieve')
    @patch('stripe.PaymentIntent.create')
    @patch('stripe.Customer.create')
    def test_credit_pack_list_stripe_checkout_and_idempotent_confirm(
        self, mock_cust_create, mock_pi_create, mock_pi_retrieve
    ):
        from apps.coaches.models import CoachColdMessageCredit, CoachCreditPurchase

        mock_cust_create.return_value = MagicMock(id='cus_credit_test_1')
        mock_pi_create.return_value = MagicMock(
            id='pi_credit_test_1',
            client_secret='pi_credit_test_1_secret_xyz',
            status='requires_payment_method',
        )
        mock_pi_retrieve.return_value = MagicMock(
            id='pi_credit_test_1',
            status='succeeded',
        )

        self.client.force_authenticate(user=self.coach_user)

        # 1. List packs + initial balance 0
        packs_res = self.client.get(reverse('coach-credit-packs'))
        self.assertEqual(packs_res.status_code, status.HTTP_200_OK)
        self.assertEqual(packs_res.data['balance'], 0)
        self.assertGreaterEqual(len(packs_res.data['packs']), 3)

        # 2. Invalid pack_id rejected
        bad_checkout = self.client.post(
            reverse('coach-credit-checkout'),
            {'pack_id': 'non_existent_pack'},
            format='json',
        )
        self.assertEqual(bad_checkout.status_code, status.HTTP_400_BAD_REQUEST)

        # 3. Checkout starter_10
        checkout_res = self.client.post(
            reverse('coach-credit-checkout'),
            {'pack_id': 'starter_10'},
            format='json',
        )
        self.assertEqual(checkout_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(checkout_res.data['credits'], 10)
        self.assertEqual(checkout_res.data['client_secret'], 'pi_credit_test_1_secret_xyz')
        purchase_id = checkout_res.data['purchase_id']

        # 4. Confirm credits
        confirm_res = self.client.post(
            reverse('coach-credit-confirm'),
            {'purchase_id': purchase_id, 'payment_intent_id': 'pi_credit_test_1'},
            format='json',
        )
        self.assertEqual(confirm_res.status_code, status.HTTP_200_OK)
        self.assertEqual(confirm_res.data['status'], CoachCreditPurchase.PurchaseStatus.SUCCEEDED)
        self.assertEqual(confirm_res.data['balance'], 10)

        credit = CoachColdMessageCredit.objects.get(coach=self.coach_profile)
        self.assertEqual(credit.balance, 10)

        # 5. Repeat confirm does not double-credit
        repeat_res = self.client.post(
            reverse('coach-credit-confirm'),
            {'purchase_id': purchase_id, 'payment_intent_id': 'pi_credit_test_1'},
            format='json',
        )
        self.assertEqual(repeat_res.status_code, status.HTTP_200_OK)
        credit.refresh_from_db()
        self.assertEqual(credit.balance, 10)

    @patch('stripe.PaymentIntent.create')
    @patch('stripe.Customer.create')
    def test_dashboard_credit_pack_crud_and_saved_card_instant_charge(
        self, mock_cust_create, mock_pi_create
    ):
        from apps.finance.models import UserPaymentProfile
        from apps.coaches.models import CoachColdMessageCredit, CreditPack

        admin_user = User.objects.create_user(
            email="credit_admin@example.com",
            password="password123",
            role="admin",
            is_staff=True,
        )
        mock_cust_create.return_value = MagicMock(id='cus_saved_card_1')
        mock_pi_create.return_value = MagicMock(
            id='pi_saved_credit_1',
            client_secret='pi_saved_credit_1_secret_abc',
            status='succeeded',
        )

        # 1. Admin creates and updates a dynamic CreditPack from dashboard
        self.client.force_authenticate(user=admin_user)
        create_res = self.client.post(
            reverse('dashboard-credit-packs-list-create'),
            {'name': 'VIP Surge Pack', 'credits': 45, 'price': '29.50', 'sort_order': 0},
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        pack_uuid = create_res.data['id']

        patch_res = self.client.patch(
            reverse('dashboard-credit-packs-detail', kwargs={'pk': pack_uuid}),
            {'name': 'VIP Mega Pack', 'credits': 50, 'price': '34.00'},
            format='json',
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data['name'], 'VIP Mega Pack')
        self.assertEqual(patch_res.data['credits'], 50)
        self.assertEqual(patch_res.data['price'], '34.00')

        # 2. Coach has a saved card -> pack list exposes has_saved_card and updated pack
        UserPaymentProfile.objects.create(
            user=self.coach_user,
            stripe_customer_id='cus_saved_card_1',
            default_payment_method_id='pm_saved_visa_4242',
            card_brand='visa',
            card_last4='4242',
            card_exp_month=12,
            card_exp_year=2028,
        )
        self.client.force_authenticate(user=self.coach_user)
        packs_res = self.client.get(reverse('coach-credit-packs'))
        self.assertEqual(packs_res.status_code, status.HTTP_200_OK)
        self.assertTrue(packs_res.data['has_saved_card'])
        self.assertEqual(packs_res.data['saved_card']['last4'], '4242')
        self.assertEqual(packs_res.data['packs'][0]['id'], pack_uuid)
        self.assertEqual(packs_res.data['packs'][0]['name'], 'VIP Mega Pack')

        # 3. Checkout charges saved card immediately and credits wallet without separate confirm
        checkout_res = self.client.post(
            reverse('coach-credit-checkout'),
            {'pack_id': pack_uuid, 'use_saved_card': True},
            format='json',
        )
        self.assertEqual(checkout_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(checkout_res.data['status'], 'SUCCEEDED')
        self.assertTrue(checkout_res.data['charged_saved_card'])
        self.assertEqual(checkout_res.data['credits_added'], 50)
        self.assertEqual(checkout_res.data['balance'], 50)
        mock_pi_create.assert_called_once()
        self.assertEqual(mock_pi_create.call_args.kwargs['payment_method'], 'pm_saved_visa_4242')
        self.assertTrue(mock_pi_create.call_args.kwargs['off_session'])
        self.assertTrue(mock_pi_create.call_args.kwargs['confirm'])

        credit = CoachColdMessageCredit.objects.get(coach=self.coach_profile)
        self.assertEqual(credit.balance, 50)

        # 4. Admin deletes custom pack cleanly
        self.client.force_authenticate(user=admin_user)
        del_res = self.client.delete(
            reverse('dashboard-credit-packs-detail', kwargs={'pk': pack_uuid}),
        )
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CreditPack.objects.filter(id=pack_uuid).exists())












