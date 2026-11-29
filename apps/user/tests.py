from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from apps.user.models import UserProfile, Onboarding, Timer
from apps.coaches.models import BookingSession, CoachProfile, Schedule, Service
from django.utils import timezone
from django.utils.timezone import now
from datetime import timedelta

User = get_user_model()

class UserOnboardingAPITest(APITestCase):
    def setUp(self):
        # Create users
        self.user = User.objects.create_user(
            email="testuser@example.com",
            password="testpassword123",
            role="user"
        )
        # Create UserProfile for the user
        self.profile = UserProfile.objects.create(
            user=self.user,
            full_name="Original Name",
            gender="female",
            age_group="18-24",
            avatar="avatar_original.png"
        )
        self.onboarding_url = reverse('onboarding')

    def test_unauthenticated_cannot_access_onboarding(self):
        response = self.client.get(self.onboarding_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        response = self.client.patch(self.onboarding_url, {})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_onboarding_and_update_profile(self):
        self.client.force_authenticate(user=self.user)
        
        # Initially, onboarding should not exist
        self.assertFalse(Onboarding.objects.filter(user_profile=self.profile).exists())

        payload = {
            "user_profile": {
                "full_name": "New Name",
                "gender": "male",
                "age_group": "25-34",
                "avatar": "avatar_new.png"
            },
            "support_goal": "move_on",
            "thoughts": "Need help moving on",
            "relationship_duration": "1_to_3_years",
            "breakup_duration": "1_to_3_months",
            "contact_status": "total_silence",
            "main_struggle": "feeling_lost",
            "emotional_state": "stuck"
        }

        response = self.client.patch(self.onboarding_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify onboarding was created
        self.assertTrue(Onboarding.objects.filter(user_profile=self.profile).exists())
        onboarding = Onboarding.objects.get(user_profile=self.profile)
        self.assertEqual(onboarding.support_goal, "move_on")
        self.assertEqual(onboarding.thoughts, "Need help moving on")

        # Verify user profile fields were updated
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.full_name, "New Name")
        self.assertEqual(self.profile.gender, "male")
        self.assertEqual(self.profile.age_group, "25-34")
        self.assertEqual(self.profile.avatar, "avatar_new.png")

        # Verify output formatting in the response
        self.assertEqual(response.data["user_profile"]["full_name"], "New Name")
        self.assertEqual(response.data["user_profile"]["gender"], "male")
        self.assertEqual(response.data["user_profile"]["age_group"], "25-34")
        self.assertTrue(response.data["user_profile"]["avatar"].startswith("http"))
        self.assertIn("avatar_new.png", response.data["user_profile"]["avatar"])

    def test_create_onboarding_with_no_contact_days(self):
        self.client.force_authenticate(user=self.user)

        payload = {
            "user_profile": {
                "full_name": "Timer Test User",
                "gender": "female",
                "age_group": "18-24",
                "avatar": "avatar_timer.png"
            },
            "support_goal": "move_on",
            "thoughts": "Starting timer",
            "relationship_duration": "1_to_3_years",
            "breakup_duration": "1_to_3_months",
            "contact_status": "total_silence",
            "main_struggle": "feeling_lost",
            "emotional_state": "stuck",
            "no_contact_days": 5
        }

        response = self.client.patch(self.onboarding_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify onboarding was created
        self.assertTrue(Onboarding.objects.filter(user_profile=self.profile).exists())

        # Verify timer was initialized
        timer = Timer.objects.filter(user_profile=self.profile, completed=False).first()
        self.assertIsNotNone(timer)
        self.assertIsNotNone(timer.started_at)
        # started_at should be approximately 5 days ago
        five_days_ago = timezone.now() - timedelta(days=5)
        self.assertAlmostEqual(timer.started_at.timestamp(), five_days_ago.timestamp(), delta=10)

    def test_update_existing_onboarding_and_profile(self):
        # Setup existing onboarding
        onboarding = Onboarding.objects.create(
            user_profile=self.profile,
            support_goal="complicated",
            thoughts="Initial thoughts",
            relationship_duration="under_3_months",
            breakup_duration="0_to_30_days",
            contact_status="breadcrumbs",
            main_struggle="urge_to_reach_out",
            emotional_state="stuck"
        )
        
        self.client.force_authenticate(user=self.user)

        payload = {
            "user_profile": {
                "full_name": "Updated Name",
                "avatar": "avatar_updated.png"
            },
            "support_goal": "move_on",
            "thoughts": "Updated thoughts",
            "no_contact_days": 3
        }

        response = self.client.patch(self.onboarding_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify onboarding was updated
        onboarding.refresh_from_db()
        self.assertEqual(onboarding.support_goal, "move_on")
        self.assertEqual(onboarding.thoughts, "Updated thoughts")
        # Ensure other fields remained intact
        self.assertEqual(onboarding.relationship_duration, "under_3_months")

        # Verify user profile fields were updated
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.full_name, "Updated Name")
        self.assertEqual(self.profile.avatar, "avatar_updated.png")
        # Ensure other profile fields remained intact
        self.assertEqual(self.profile.gender, "female")
        self.assertEqual(self.profile.age_group, "18-24")

    def test_get_onboarding(self):
        onboarding = Onboarding.objects.create(
            user_profile=self.profile,
            support_goal="move_on",
            thoughts="Some thoughts",
            relationship_duration="under_3_months",
            breakup_duration="0_to_30_days",
            contact_status="breadcrumbs",
            main_struggle="urge_to_reach_out",
            emotional_state="stuck"
        )
        
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.onboarding_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.assertEqual(response.data["support_goal"], "move_on")
        self.assertEqual(response.data["user_profile"]["full_name"], "Original Name")
        self.assertTrue(response.data["user_profile"]["avatar"].startswith("http"))
        self.assertIn("avatar_original.png", response.data["user_profile"]["avatar"])


class HomeAndTimerAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="hometestuser@example.com",
            password="testpassword123",
            role="user"
        )
        self.profile = UserProfile.objects.create(
            user=self.user,
            full_name="Home User",
            gender="male",
            age_group="25-34"
        )
        self.home_url = reverse('home')
        self.reset_timer_url = reverse('reset-timer')

    def test_home_without_running_timer(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.home_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["full_name"], "Home User")
        self.assertIsNone(response.data["start_time"])

    def test_home_returns_today_daily_wisdom(self):
        from apps.ai.models import DailyWisdomQuote
        today = timezone.now().date()
        DailyWisdomQuote.objects.create(date=today, quote="Today is full of hope.")

        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.home_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["daily_wisdom"], "Today is full of hope.")

    def test_home_fallback_to_latest_daily_wisdom_when_no_quote_for_today(self):
        from apps.ai.models import DailyWisdomQuote
        yesterday = timezone.now().date() - timedelta(days=1)
        DailyWisdomQuote.objects.create(date=yesterday, quote="Yesterday wisdom.")

        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.home_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["daily_wisdom"], "Yesterday wisdom.")

    def test_home_with_running_timer(self):
        started_time = timezone.now() - timedelta(days=2)
        Timer.objects.create(
            user_profile=self.profile,
            started_at=started_time,
            completed=False
        )
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.home_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["full_name"], "Home User")
        self.assertIsNotNone(response.data["start_time"])

    def test_reset_timer(self):
        # Create an existing active timer
        old_timer = Timer.objects.create(
            user_profile=self.profile,
            started_at=timezone.now() - timedelta(days=1),
            completed=False
        )
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.reset_timer_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["detail"], "Timer reset successfully.")

        # Old timer should be marked completed
        old_timer.refresh_from_db()
        self.assertTrue(old_timer.completed)
        self.assertIsNotNone(old_timer.ended_at)

        # A new running timer should exist
        new_timer = Timer.objects.filter(user_profile=self.profile, completed=False).first()
        self.assertIsNotNone(new_timer)
        self.assertNotEqual(new_timer.id, old_timer.id)

    def test_home_user_without_profile(self):
        user_without_profile = User.objects.create_user(
            email="noprofile@example.com",
            password="testpassword123",
            role="user"
        )
        self.client.force_authenticate(user=user_without_profile)
        response = self.client.get(self.home_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["full_name"])
        self.assertIsNone(response.data["start_time"])

    def test_reset_timer_without_profile(self):
        user_without_profile = User.objects.create_user(
            email="noprofile2@example.com",
            password="testpassword123",
            role="user"
        )
        self.client.force_authenticate(user=user_without_profile)
        response = self.client.post(self.reset_timer_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class UserProfileAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="profileuser@example.com",
            password="testpassword123",
            role="user"
        )
        self.profile = UserProfile.objects.create(
            user=self.user,
            full_name="Original Name",
            gender="male",
            age_group="25-34",
            bio="My original bio",
            avatar="avatar_original.png"
        )
        self.profile_url = reverse('user-profile')

    def test_unauthenticated_cannot_access_profile(self):
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        response = self.client.patch(self.profile_url, {"full_name": "New Name"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_profile(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "profileuser@example.com")
        self.assertEqual(response.data["full_name"], "Original Name")
        self.assertEqual(response.data["gender"], "male")
        self.assertEqual(response.data["age_group"], "25-34")
        self.assertEqual(response.data["bio"], "My original bio")
        self.assertTrue(response.data["avatar"].startswith("http"))
        self.assertIn("avatar_original.png", response.data["avatar"])

    def test_patch_profile(self):
        self.client.force_authenticate(user=self.user)
        payload = {
            "full_name": "Updated Name",
            "bio": "Updated bio text",
            "gender": "female",
            "age_group": "35-44",
            "avatar": "https://example.com/new_avatar.jpg"
        }
        response = self.client.patch(self.profile_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["full_name"], "Updated Name")
        self.assertEqual(response.data["bio"], "Updated bio text")
        self.assertEqual(response.data["gender"], "female")
        self.assertEqual(response.data["age_group"], "35-44")
        self.assertEqual(response.data["avatar"], "https://example.com/new_avatar.jpg")

        self.profile.refresh_from_db()
        self.assertEqual(self.profile.full_name, "Updated Name")
        self.assertEqual(self.profile.bio, "Updated bio text")
        self.assertEqual(self.profile.gender, "female")
        self.assertEqual(self.profile.age_group, "35-44")

    def test_invalid_choices_rejected(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.patch(self.profile_url, {"gender": "invalid_gender"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("gender", response.data)

        response = self.client.patch(self.profile_url, {"age_group": "invalid_age"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("age_group", response.data)

    def test_get_or_create_when_profile_does_not_exist(self):
        user_new = User.objects.create_user(
            email="brandnew@example.com",
            password="testpassword123",
            role="user"
        )
        self.client.force_authenticate(user=user_new)
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "brandnew@example.com")
        self.assertTrue(UserProfile.objects.filter(user=user_new).exists())


class UserSessionsListAPITest(APITestCase):
    def setUp(self):
        self.coach_user = User.objects.create_user(
            email="session_coach@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Session"
        )
        self.other_coach_profile = CoachProfile.objects.create(
            user=User.objects.create_user(
                email="session_other_coach@example.com",
                password="password123",
                role="coach"
            ),
            name="Coach Other"
        )
        self.user = User.objects.create_user(
            email="session_user@example.com",
            password="password123",
            role="user"
        )
        self.other_user = User.objects.create_user(
            email="session_other_user@example.com",
            password="password123",
            role="user"
        )

        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Career Coaching",
            duration=45,
            price=Decimal("80.00"),
            is_active=True
        )
        self.other_service = Service.objects.create(
            coach=self.other_coach_profile,
            title="Life Coaching",
            duration=60,
            price=Decimal("120.00"),
            is_active=True
        )

        now_dt = now()
        self.upcoming_schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Upcoming Session",
            start_time=now_dt + timedelta(hours=2),
            end_time=now_dt + timedelta(hours=2, minutes=45)
        )
        self.upcoming_booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.user,
            service=self.service,
            schedule=self.upcoming_schedule,
            status='CONFIRMED',
            meeting_link="https://meet.example.com/upcoming"
        )

        self.completed_schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Completed Session",
            start_time=now_dt - timedelta(days=2),
            end_time=now_dt - timedelta(days=2) + timedelta(minutes=45)
        )
        self.completed_booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.user,
            service=self.service,
            schedule=self.completed_schedule,
            status='COMPLETED'
        )

        self.cancelled_schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Cancelled Session",
            start_time=now_dt + timedelta(hours=5),
            end_time=now_dt + timedelta(hours=5, minutes=45)
        )
        self.cancelled_booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.user,
            service=self.service,
            schedule=self.cancelled_schedule,
            status='CANCELLED'
        )

        self.other_user_booking = BookingSession.objects.create(
            coach=self.other_coach_profile,
            user=self.other_user,
            service=self.other_service,
            schedule=self.upcoming_schedule,
            status='CONFIRMED'
        )

        self.url = reverse('user-sessions')

    def test_unauthenticated_cannot_list_sessions(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_returns_only_own_sessions(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 3)

        returned_ids = {row['id'] for row in response.data['results']}
        self.assertEqual(returned_ids, {
            str(self.upcoming_booking.id),
            str(self.completed_booking.id),
            str(self.cancelled_booking.id),
        })

    def test_session_payload_fields(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {'filter': 'upcoming'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        row = response.data['results'][0]
        self.assertEqual(row['id'], str(self.upcoming_booking.id))
        self.assertEqual(row['coach_id'], str(self.coach_profile.id))
        self.assertEqual(row['coach_name'], 'Coach Session')
        self.assertIsNone(row['coach_avatar'])
        self.assertEqual(row['title'], 'Upcoming Session')
        self.assertEqual(row['duration'], 45)
        self.assertEqual(row['status'], 'CONFIRMED')
        self.assertEqual(row['meeting_link'], "https://meet.example.com/upcoming")
        self.assertIn('start_time', row)
        self.assertIn('end_time', row)
        self.assertIn('booked_at', row)

    def test_filter_upcoming(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {'filter': 'upcoming'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(self.upcoming_booking.id))

    def test_filter_completed(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {'filter': 'completed'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(self.completed_booking.id))

    def test_filter_past(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {'filter': 'past'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(self.completed_booking.id))

    def test_filter_cancelled(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {'filter': 'cancelled'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(self.cancelled_booking.id))

    def test_invalid_filter_rejected(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {'filter': 'bogus'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('filter', response.data)

    def test_search_and_ordering(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url, {'search': 'Session'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 3)

        response = self.client.get(self.url, {'search': 'Other'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)

        response = self.client.get(self.url, {'ordering': '-date'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [row['id'] for row in response.data['results']],
            [
                str(self.cancelled_booking.id),
                str(self.upcoming_booking.id),
                str(self.completed_booking.id),
            ]
        )

        response = self.client.get(self.url, {'ordering': 'date'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [row['id'] for row in response.data['results']],
            [
                str(self.completed_booking.id),
                str(self.upcoming_booking.id),
                str(self.cancelled_booking.id),
            ]
        )


class UserSessionCancellationAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="client@example.com",
            password="testpassword123",
            role="user"
        )
        self.other_user = User.objects.create_user(
            email="otherclient@example.com",
            password="testpassword123",
            role="user"
        )
        self.coach_user = User.objects.create_user(
            email="coach72@example.com",
            password="testpassword123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach 72h Notice",
            verified=True,
            status='approved',
            cancellation_prior="72h"
        )
        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Mindset Deep Dive",
            duration=60,
            price=Decimal('150.00'),
            is_active=True
        )

        from apps.coaches.models import Availability
        # Availability on Monday through Sunday 08:00 - 20:00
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

        # 1. Booking far in future (100 hours away, safely > 72 hours)
        self.schedule_far = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 100h Away",
            start_time=self.now_dt + timedelta(hours=100),
            end_time=self.now_dt + timedelta(hours=101)
        )
        self.booking_cancellable = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.user,
            service=self.service,
            schedule=self.schedule_far,
            status='CONFIRMED',
            meeting_link="https://meet.example.com/far"
        )

        # 2. Booking soon (48 hours away, < 72 hours notice required)
        self.schedule_soon = Schedule.objects.create(
            coach=self.coach_profile,
            title="Session 48h Away",
            start_time=self.now_dt + timedelta(hours=48),
            end_time=self.now_dt + timedelta(hours=49)
        )
        self.booking_too_late = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.user,
            service=self.service,
            schedule=self.schedule_soon,
            status='CONFIRMED',
            meeting_link="https://meet.example.com/soon"
        )

    def test_upcoming_session_payload_includes_cancellation_fields(self):
        self.client.force_authenticate(user=self.user)
        url = reverse('user-sessions')
        response = self.client.get(url, {'filter': 'upcoming'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = {r['id']: r for r in response.data['results']}
        self.assertIn(str(self.booking_cancellable.id), results)
        self.assertIn(str(self.booking_too_late.id), results)

        cancellable_data = results[str(self.booking_cancellable.id)]
        self.assertEqual(cancellable_data['cancellation_prior'], "72h")
        self.assertEqual(cancellable_data['cancellation_prior_hours'], 72)
        self.assertTrue(cancellable_data['can_cancel'])
        self.assertIsNone(cancellable_data['cancellation_reason'])
        self.assertIsNotNone(cancellable_data['coach'])
        self.assertEqual(cancellable_data['coach']['id'], str(self.coach_profile.id))
        self.assertEqual(cancellable_data['coach']['name'], "Coach 72h Notice")

        too_late_data = results[str(self.booking_too_late.id)]
        self.assertEqual(too_late_data['cancellation_prior'], "72h")
        self.assertEqual(too_late_data['cancellation_prior_hours'], 72)
        self.assertFalse(too_late_data['can_cancel'])

    def test_cancel_session_success_outside_window(self):
        from apps.coaches.services.bookings import get_available_slots
        self.client.force_authenticate(user=self.user)

        target_date = self.schedule_far.start_time.date()
        # Verify slot is not available while booked
        slots_before = get_available_slots(self.service.id, target_date)
        slot_starts_before = [s['start_time'] for s in slots_before]
        self.assertNotIn(self.schedule_far.start_time, slot_starts_before)

        # Cancel endpoint
        cancel_url = reverse('user-cancel-session', kwargs={'id': self.booking_cancellable.id})
        response = self.client.post(cancel_url, {'cancellation_reason': 'Urgent business trip'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(self.booking_cancellable.id))
        self.assertEqual(response.data['status'], "CANCELLED")
        self.assertIsNotNone(response.data['cancelled_at'])
        self.assertEqual(response.data['released_slot']['start_time'], self.schedule_far.start_time.isoformat())
        self.assertEqual(response.data['released_slot']['end_time'], self.schedule_far.end_time.isoformat())

        # Verify DB state
        self.booking_cancellable.refresh_from_db()
        self.assertEqual(self.booking_cancellable.status, 'CANCELLED')
        self.assertEqual(self.booking_cancellable.cancellation_reason, 'Urgent business trip')
        self.assertIsNotNone(self.booking_cancellable.cancelled_at)

        # Verify slot is released and immediately available again
        slots_after = get_available_slots(self.service.id, target_date)
        slot_starts_after = [s['start_time'] for s in slots_after]
        self.assertIn(self.schedule_far.start_time, slot_starts_after)

    def test_cancel_session_via_users_plural_endpoint(self):
        self.client.force_authenticate(user=self.user)
        # Using plural /api/v1/users/sessions/{id}/cancel/
        url = f"/api/v1/users/sessions/{self.booking_cancellable.id}/cancel/"
        response = self.client.post(url, {'reason': 'Change of plans'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "CANCELLED")

    def test_cancel_session_fails_inside_cancellation_window(self):
        self.client.force_authenticate(user=self.user)
        cancel_url = reverse('user-cancel-session', kwargs={'id': self.booking_too_late.id})
        response = self.client.post(cancel_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data['detail'],
            "This session can only be cancelled at least 72 hours before it begins."
        )
        self.assertEqual(response.data['cancellation_prior_hours'], 72)
        self.assertFalse(response.data['can_cancel'])

        # Verify session is still CONFIRMED
        self.booking_too_late.refresh_from_db()
        self.assertEqual(self.booking_too_late.status, 'CONFIRMED')

    def test_cannot_cancel_already_cancelled_session(self):
        self.client.force_authenticate(user=self.user)
        self.booking_cancellable.status = 'CANCELLED'
        self.booking_cancellable.save()

        cancel_url = reverse('user-cancel-session', kwargs={'id': self.booking_cancellable.id})
        response = self.client.post(cancel_url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], "Session is already cancelled.")

    def test_cannot_cancel_past_session(self):
        self.client.force_authenticate(user=self.user)
        schedule_past = Schedule.objects.create(
            coach=self.coach_profile,
            title="Past Session",
            start_time=self.now_dt - timedelta(hours=2),
            end_time=self.now_dt - timedelta(hours=1)
        )
        booking_past = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.user,
            service=self.service,
            schedule=schedule_past,
            status='CONFIRMED'
        )

        cancel_url = reverse('user-cancel-session', kwargs={'id': booking_past.id})
        response = self.client.post(cancel_url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], "Cannot cancel a session that has already started or passed.")

    def test_cannot_cancel_other_users_session(self):
        self.client.force_authenticate(user=self.other_user)
        cancel_url = reverse('user-cancel-session', kwargs={'id': self.booking_cancellable.id})
        response = self.client.post(cancel_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_cannot_cancel_session(self):
        cancel_url = reverse('user-cancel-session', kwargs={'id': self.booking_cancellable.id})
        response = self.client.post(cancel_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class UserRescheduleAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='client_reschedule@example.com',
            password='testpassword123',
            role='user'
        )
        self.other_user = User.objects.create_user(
            email='other_client@example.com',
            password='testpassword123',
            role='user'
        )
        self.coach_user = User.objects.create_user(
            email='coach_reschedule@example.com',
            password='testpassword123',
            role='coach'
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Reschedule",
            verified=True,
            status='approved',
            cancellation_prior="24h"
        )
        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="60-min Life Coaching",
            duration=60,
            price=Decimal('120.00'),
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

        # Active upcoming booking session
        self.schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Original Session",
            start_time=self.now_dt + timedelta(days=2, hours=2),
            end_time=self.now_dt + timedelta(days=2, hours=3)
        )
        self.booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.user,
            service=self.service,
            schedule=self.schedule,
            status='CONFIRMED',
            meeting_link="https://meet.example.com/original"
        )

    def test_user_can_request_reschedule(self):
        self.client.force_authenticate(user=self.user)
        target_dt = self.now_dt + timedelta(days=3)
        target_date = target_dt.date()
        target_time = "10:00:00"

        url = reverse('user-reschedule-session', kwargs={'id': self.booking.id})
        response = self.client.post(url, {
            'date': target_date.strftime('%Y-%m-%d'),
            'start_time': target_time,
            'reason': 'Need to move due to dentist appointment'
        })

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'PENDING')
        self.assertEqual(response.data['booking_id'], str(self.booking.id))
        self.assertEqual(response.data['reason'], 'Need to move due to dentist appointment')
        self.assertIsNotNone(response.data['desired_start_time'])
        self.assertIsNotNone(response.data['desired_end_time'])

        from apps.coaches.models import BookingRescheduleRequest
        req = BookingRescheduleRequest.objects.get(id=response.data['id'])
        self.assertEqual(req.status, BookingRescheduleRequest.RescheduleStatus.PENDING)
        self.assertEqual(req.requested_by, self.user)

        # Verify coach notification was created
        from apps.main.models import Notification
        notif = Notification.objects.filter(user=self.coach_user, type='SESSION_RESCHEDULE').first()
        self.assertIsNotNone(notif)

    def test_user_can_request_reschedule_via_plural_endpoint(self):
        self.client.force_authenticate(user=self.user)
        target_dt = self.now_dt + timedelta(days=4)
        url = f"/api/v1/users/sessions/{self.booking.id}/reschedule/"
        response = self.client.post(url, {
            'date': target_dt.date().strftime('%Y-%m-%d'),
            'start_time': "11:00:00",
            'reason': 'Plural endpoint test'
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'PENDING')

    def test_cannot_request_reschedule_with_invalid_or_conflicting_slot(self):
        self.client.force_authenticate(user=self.user)
        target_dt = self.now_dt + timedelta(days=3)

        # 1. Outside coach availability (04:00 AM)
        url = reverse('user-reschedule-session', kwargs={'id': self.booking.id})
        response = self.client.post(url, {
            'date': target_dt.date().strftime('%Y-%m-%d'),
            'start_time': "04:00:00"
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("weekly availability", response.data['detail'])

        # 2. Overlapping existing booking
        other_schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Other Booking",
            start_time=target_dt.replace(hour=14, minute=0),
            end_time=target_dt.replace(hour=15, minute=0)
        )
        BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.other_user,
            service=self.service,
            schedule=other_schedule,
            status='CONFIRMED'
        )

        response = self.client.post(url, {
            'date': target_dt.date().strftime('%Y-%m-%d'),
            'start_time': "14:00:00"
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("overlaps with an existing booking", response.data['detail'])

    def test_cannot_request_duplicate_pending_reschedule(self):
        self.client.force_authenticate(user=self.user)
        target_dt = self.now_dt + timedelta(days=3)
        url = reverse('user-reschedule-session', kwargs={'id': self.booking.id})
        payload = {
            'date': target_dt.date().strftime('%Y-%m-%d'),
            'start_time': "10:00:00"
        }
        res1 = self.client.post(url, payload)
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)

        # Second attempt while first is pending
        res2 = self.client.post(url, payload)
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already pending", res2.data['detail'])

    def test_cannot_reschedule_cancelled_or_completed_session(self):
        self.client.force_authenticate(user=self.user)
        self.booking.status = 'CANCELLED'
        self.booking.save()

        target_dt = self.now_dt + timedelta(days=3)
        url = reverse('user-reschedule-session', kwargs={'id': self.booking.id})
        response = self.client.post(url, {
            'date': target_dt.date().strftime('%Y-%m-%d'),
            'start_time': "10:00:00"
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Cannot reschedule a cancelled session", response.data['detail'])

    def test_user_can_list_and_cancel_own_reschedule_request(self):
        self.client.force_authenticate(user=self.user)
        target_dt = self.now_dt + timedelta(days=3)
        create_url = reverse('user-reschedule-session', kwargs={'id': self.booking.id})
        create_res = self.client.post(create_url, {
            'date': target_dt.date().strftime('%Y-%m-%d'),
            'start_time': "10:00:00",
            'reason': 'Change of plans'
        })
        req_id = create_res.data['id']

        # List endpoint
        list_url = reverse('user-reschedule-requests-list')
        list_res = self.client.get(list_url)
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        ids = [item['id'] for item in list_res.data['results']]
        self.assertIn(req_id, ids)

        # Cancel endpoint
        cancel_url = reverse('user-cancel-reschedule-request', kwargs={'id': req_id})
        cancel_res = self.client.post(cancel_url)
        self.assertEqual(cancel_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_res.data['status'], 'CANCELLED')

        # Cannot cancel again
        cancel_again = self.client.post(cancel_url)
        self.assertEqual(cancel_again.status_code, status.HTTP_400_BAD_REQUEST)

    def test_session_serializer_reflects_pending_reschedule(self):
        self.client.force_authenticate(user=self.user)
        sessions_url = reverse('user-sessions')
        res_before = self.client.get(sessions_url, {'filter': 'upcoming'})
        item_before = [s for s in res_before.data['results'] if s['id'] == str(self.booking.id)][0]
        self.assertFalse(item_before['has_pending_reschedule'])
        self.assertIsNone(item_before['pending_reschedule'])

        # Create request
        target_dt = self.now_dt + timedelta(days=3)
        create_url = reverse('user-reschedule-session', kwargs={'id': self.booking.id})
        self.client.post(create_url, {
            'date': target_dt.date().strftime('%Y-%m-%d'),
            'start_time': "10:00:00"
        })

        res_after = self.client.get(sessions_url, {'filter': 'upcoming'})
        item_after = [s for s in res_after.data['results'] if s['id'] == str(self.booking.id)][0]
        self.assertTrue(item_after['has_pending_reschedule'])
        self.assertIsNotNone(item_after['pending_reschedule'])
        self.assertEqual(item_after['pending_reschedule']['desired_start_time'][:10], target_dt.date().strftime('%Y-%m-%d'))



