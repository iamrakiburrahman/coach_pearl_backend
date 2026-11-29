import uuid
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from rest_framework import status
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
from apps.user.models import UserProfile, Timer, Journal, Onboarding
from decimal import Decimal
from apps.user.enums import EmotionalState
from apps.coaches.models import (
    CoachProfile, Service, Schedule, BookingSession, FeaturedCoach,
    CoachStripeAccount, CoachWallet, PayoutRequest, WalletTransaction,
    BiddingSession, BiddingSlot, CoachBid, BiddingLotteryTicket, BiddingTicketPurchase
)
from apps.finance.models import ServicePayment, Plan, Subscription
from apps.chat.models import Conversation, ConversationParticipant, ConversationMessage, Call
from apps.main.models import Report
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from unittest.mock import patch, MagicMock

User = get_user_model()

class DashboardUserManagementTests(APITestCase):
    def setUp(self):
        # Create an admin user
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        # Create a coach user
        self.coach = User.objects.create_user(
            email="coach@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_token = str(AccessToken.for_user(self.coach))

        # Create normal users
        self.user1 = User.objects.create_user(
            email="michael.dunphy@gmail.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.profile1, _ = UserProfile.objects.get_or_create(user=self.user1)
        self.profile1.full_name = "Michael Dunphy"
        self.profile1.status = UserProfile.ProfileStatus.ACTIVE
        self.profile1.save()

        # Timer for user1 (45 days no contact)
        self.timer1 = Timer.objects.create(
            user_profile=self.profile1,
            completed=False,
            started_at=timezone.now() - timedelta(days=45)
        )

        self.user2 = User.objects.create_user(
            email="bonnie_g12@gmail.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.profile2, _ = UserProfile.objects.get_or_create(user=self.user2)
        self.profile2.full_name = "Bonnie Green"
        self.profile2.status = UserProfile.ProfileStatus.FLAGGED
        self.profile2.save()

        # Timer for user2 (12 days no contact)
        self.timer2 = Timer.objects.create(
            user_profile=self.profile2,
            completed=False,
            started_at=timezone.now() - timedelta(days=12)
        )

        self.user3 = User.objects.create_user(
            email="leslie_livingston@gmail.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.profile3, _ = UserProfile.objects.get_or_create(user=self.user3)
        self.profile3.full_name = "Leslie Livingston"
        self.profile3.status = UserProfile.ProfileStatus.BLOCKED
        self.profile3.save()

        # No timer for user3

        # Create a coach profile
        self.coach_profile, _ = CoachProfile.objects.get_or_create(
            user=self.coach,
            name="Coach Pearl"
        )
        
        # Create a service
        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Video Call",
            duration=30,
            price=154.00,
            is_active=True
        )
        
        # Create schedules
        self.schedule_completed = Schedule.objects.create(
            coach=self.coach_profile,
            title="Completed Session Slot",
            start_time=timezone.now() - timedelta(days=5),
            end_time=timezone.now() - timedelta(days=5) + timedelta(minutes=30)
        )
        self.schedule_upcoming = Schedule.objects.create(
            coach=self.coach_profile,
            title="Upcoming Session Slot",
            start_time=timezone.now() + timedelta(days=5),
            end_time=timezone.now() + timedelta(days=5) + timedelta(minutes=30)
        )
        
        # Create completed booking
        self.booking_completed = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.user1,
            service=self.service,
            schedule=self.schedule_completed,
            status='COMPLETED'
        )
        
        # Create upcoming booking
        self.booking_upcoming = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.user1,
            service=self.service,
            schedule=self.schedule_upcoming,
            status='PENDING'
        )
        
        # Create payment
        self.payment = ServicePayment.objects.create(
            booking=self.booking_completed,
            user=self.user1,
            coach=self.coach_profile,
            amount=154.00,
            payment_method="card",
            transaction_id="tx_12345",
            status="SUCCEEDED",
            paid_at=timezone.now() - timedelta(days=5)
        )
        
        # Create completed timer (relapse)
        self.timer_completed = Timer.objects.create(
            user_profile=self.profile1,
            completed=True,
            started_at=timezone.now() - timedelta(days=60),
            ended_at=timezone.now() - timedelta(days=46)
        )
        
        # Create journal entry
        self.journal = Journal.objects.create(
            user_profile=self.profile1,
            content="My first journal entry content"
        )
        
        # Create conversation, participant, message and call
        self.conversation = Conversation.objects.create(type='DIRECT')
        ConversationParticipant.objects.create(conversation=self.conversation, user=self.user1)
        ConversationParticipant.objects.create(conversation=self.conversation, user=self.coach)
        
        ConversationMessage.objects.create(
            conversation=self.conversation,
            sender=self.user1,
            message="Hello Coach!"
        )
        
        Call.objects.create(
            conversation=self.conversation,
            caller=self.user1,
            receiver=self.coach,
            type='VIDEO',
            status='COMPLETED',
            started_at=timezone.now() - timedelta(days=2),
            ended_at=timezone.now() - timedelta(days=2) + timedelta(minutes=15)
        )

        # URL mappings
        self.list_url = reverse('dashboard-users-list')
        self.stats_url = reverse('dashboard-stats')
        self.login_url = reverse('dashboard-login')
        self.detail_overview_url = reverse('dashboard-user-detail-overview', kwargs={'pk': self.user1.id})
        self.completed_sessions_url = reverse('dashboard-user-completed-sessions', kwargs={'pk': self.user1.id})
        self.upcoming_sessions_url = reverse('dashboard-user-upcoming-sessions', kwargs={'pk': self.user1.id})
        self.payments_url = reverse('dashboard-user-payments', kwargs={'pk': self.user1.id})

    def get_status_update_url(self, user_id):
        return reverse('dashboard-users-status-update', kwargs={'pk': user_id})

    def test_access_control(self):
        # Anonymous users denied list access
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # Coach users (non-admin) denied list access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.coach_token}')
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin users allowed list access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_users(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Should only list normal users (user1, user2, user3), not admin or coach
        self.assertEqual(response.data['count'], 3)
        
        # Verify fields in serialized result
        user_list = response.data['results']
        user1_data = next(u for u in user_list if u['email'] == self.user1.email)
        self.assertEqual(user1_data['full_name'], "Michael Dunphy")
        self.assertEqual(user1_data['status'], "Active")
        self.assertEqual(user1_data['no_contact_days'], "45 Days")
        self.assertEqual(user1_data['join_date'], self.user1.joined_at.strftime('%d/%m/%Y'))

    def test_list_users_search(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        
        # Search by full name (case insensitive partial match)
        response = self.client.get(self.list_url, {'search': 'michael'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['full_name'], "Michael Dunphy")

        # Search by email
        response = self.client.get(self.list_url, {'search': 'bonnie_g12'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['full_name'], "Bonnie Green")

    def test_list_users_filter_status(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        
        # Filter by Active
        response = self.client.get(self.list_url, {'status': 'active'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], "Active")

        # Filter by Flagged
        response = self.client.get(self.list_url, {'status': 'flagged'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], "Flagged")

        # Filter by Blocked
        response = self.client.get(self.list_url, {'status': 'blocked'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], "Blocked")

    def test_status_update(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        
        url = self.get_status_update_url(self.user1.id)
        
        # Flag user1
        response = self.client.patch(url, {'status': 'flagged'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "Flagged")
        
        self.profile1.refresh_from_db()
        self.assertEqual(self.profile1.status, UserProfile.ProfileStatus.FLAGGED)

        # Block user1
        response = self.client.patch(url, {'status': 'blocked'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "Blocked")
        
        # Block user1 with source=ai_reports
        from apps.ai.models import AIReport
        report = AIReport.objects.create(
            user=self.user1,
            user_type='user',
            message='Inappropriate behavior detected.',
            is_resolved=False
        )
        response = self.client.patch(f"{url}?source=ai_reports", {'status': 'blocked'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        report.refresh_from_db()
        self.assertTrue(report.is_blocked)

        # Invalid status validation
        response = self.client.patch(url, {'status': 'invalid_status'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_status_update_non_existent_or_wrong_role(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        
        # Try updating status of a coach
        url = self.get_status_update_url(self.coach.id)
        response = self.client.patch(url, {'status': 'blocked'})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_user_management_stats(self):
        # Update user last_login to make them active today
        self.user1.last_login = timezone.now() - timedelta(hours=2)
        self.user1.save()
        self.user2.last_login = timezone.now() - timedelta(hours=12)
        self.user2.save()
        # user3 logged in 3 days ago (not active today)
        self.user3.last_login = timezone.now() - timedelta(days=3)
        self.user3.save()

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.stats_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.assertEqual(response.data['total_users'], 3)
        self.assertEqual(response.data['active_today'], 2)
        self.assertEqual(response.data['flagged'], 1)
        self.assertEqual(response.data['blocked'], 1)

    def test_admin_login(self):
        # Test admin login succeeds
        response = self.client.post(self.login_url, {
            'email': 'admin@example.com',
            'password': 'Password@123'
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertEqual(response.data['role'], 'admin')

        # Test regular user login fails through dashboard
        response = self.client.post(self.login_url, {
            'email': 'michael.dunphy@gmail.com',
            'password': 'Password@123'
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'][0], 'Admin users only are allowed to login through this endpoint.')

        # Test invalid credentials fail
        response = self.client.post(self.login_url, {
            'email': 'admin@example.com',
            'password': 'WrongPassword'
        })
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_detail_overview(self):
        # Set an avatar on profile1
        self.profile1.avatar = "avatars/michael.jpg"
        self.profile1.save()

        # Access overview as admin
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.detail_overview_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify details
        self.assertEqual(response.data['id'], str(self.user1.id))
        self.assertEqual(response.data['full_name'], "Michael Dunphy")
        self.assertEqual(response.data['email'], "michael.dunphy@gmail.com")
        self.assertIsNotNone(response.data['avatar'])
        self.assertTrue(response.data['avatar'].startswith("http"))
        self.assertIn("media/avatars/michael.jpg", response.data['avatar'])
        self.assertEqual(response.data['status'], "Active")
        self.assertEqual(response.data['no_contact_days'], 45)
        self.assertEqual(response.data['total_sessions'], 2)
        self.assertEqual(response.data['total_spent'], "$154.00")
        
        # Verify Activity Overview metrics
        activity = response.data['activity_overview']
        self.assertEqual(activity['journal_entries']['count'], 1)
        self.assertEqual(activity['journal_entries']['label'], "Total Entries")
        self.assertEqual(activity['total_text_with_coaches']['count'], 1)
        self.assertEqual(activity['total_text_with_coaches']['label'], "Total Message")
        self.assertEqual(activity['total_call_with_coaches']['count'], 1)
        self.assertEqual(activity['total_call_with_coaches']['label'], "Total Entries")
        self.assertEqual(activity['time_relapsed']['count'], 1)
        self.assertTrue(activity['time_relapsed']['label'].startswith("Last on "))

    def test_user_completed_sessions(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.completed_sessions_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        
        session = response.data['results'][0]
        self.assertEqual(session['coach_name'], "Coach Pearl")
        self.assertIn("30 Mins (Video Call)", session['date_info'])
        self.assertEqual(session['price'], "$154.00")
        self.assertEqual(session['status'], "Complete")

    def test_user_upcoming_sessions(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.upcoming_sessions_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        
        session = response.data['results'][0]
        self.assertEqual(session['coach_name'], "Coach Pearl")
        self.assertIn("30 Mins (Video Call)", session['date_info'])
        self.assertEqual(session['status'], "Pending")

    def test_user_payments_history(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payments_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        
        payment = response.data['results'][0]
        self.assertEqual(payment['coach_name'], "Coach Pearl")
        self.assertIn("via Card", payment['date_info'])
        self.assertEqual(payment['price'], "$154.00")
        self.assertEqual(payment['status'], "Complete")


class DashboardCoachManagementTests(APITestCase):
    def setUp(self):
        # Create an admin user
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        # Create a coach user
        self.coach_user = User.objects.create_user(
            email="coach@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_token = str(AccessToken.for_user(self.coach_user))

        # Create coach profiles
        self.coach_profile_approved = CoachProfile.objects.create(
            user=self.coach_user,
            name="Robert Perry",
            status=CoachProfile.CoachStatus.APPROVED,
            rating=4.80,
            total_reviews=10,
            specialties=["Life Coaching", "Anxiety & Stress Management"]
        )

        self.coach_user_pending = User.objects.create_user(
            email="pending_coach@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile_pending = CoachProfile.objects.create(
            user=self.coach_user_pending,
            name="Karen Nelson",
            status=CoachProfile.CoachStatus.PENDING,
            rating=0.00,
            total_reviews=0,
            specialties=["Divorce Support"]
        )

        self.coach_user_rejected = User.objects.create_user(
            email="rejected_coach@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile_rejected = CoachProfile.objects.create(
            user=self.coach_user_rejected,
            name="Bonnie Green",
            status=CoachProfile.CoachStatus.REJECTED,
            rating=0.00,
            total_reviews=0,
            specialties=["Health & Wellness"]
        )

        # Featured slot setup
        FeaturedCoach.objects.create(
            coach=self.coach_profile_approved,
            slot_number=1
        )

        # Session and payment setup (for current month)
        self.service = Service.objects.create(
            coach=self.coach_profile_approved,
            title="Emotional healing session",
            duration=45,
            price=150.00,
            is_active=True
        )

        self.client_user = User.objects.create_user(
            email="client@example.com",
            password="Password@123",
            role=User.Roles.USER
        )

        # Current month schedule and booking (completed)
        now = timezone.now()
        self.schedule_completed = Schedule.objects.create(
            coach=self.coach_profile_approved,
            title="Completed Session",
            start_time=now,
            end_time=now + timedelta(minutes=45)
        )

        self.booking_completed = BookingSession.objects.create(
            coach=self.coach_profile_approved,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule_completed,
            status='COMPLETED'
        )

        self.payment = ServicePayment.objects.create(
            booking=self.booking_completed,
            user=self.client_user,
            coach=self.coach_profile_approved,
            amount=150.00,
            payment_method="stripe",
            transaction_id="tx_coach_test_123",
            status="SUCCEEDED",
            paid_at=now
        )

        # Coach Subscription
        self.plan_elite = Plan.objects.create(
            name="Elite",
            price=199.00,
            type=Plan.PlanType.COACH,
            duration_days=30,
            features=["Unlimited sessions"]
        )
        self.subscription_elite = Subscription.objects.create(
            user=self.coach_user,
            plan=self.plan_elite,
            status=Subscription.SubscriptionStatus.ACTIVE
        )

        # URL mappings
        self.list_url = reverse('dashboard-coaches-list')
        self.stats_url = reverse('dashboard-coaches-stats')
        self.performance_url = reverse('dashboard-coaches-performance-list')

    def get_status_update_url(self, coach_profile_id):
        return reverse('dashboard-coaches-status-update', kwargs={'pk': coach_profile_id})

    def test_access_control(self):
        # Anonymous users denied access
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # Coach users (non-admin) denied access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.coach_token}')
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin users allowed access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_coaches(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 3)

        results = response.data['results']
        
        # Verify approved coach fields
        approved_coach = next(c for c in results if c['id'] == str(self.coach_profile_approved.id))
        self.assertEqual(approved_coach['name'], "Robert Perry")
        self.assertEqual(approved_coach['email'], "coach@example.com")
        self.assertEqual(approved_coach['status'], "Approved")
        self.assertEqual(approved_coach['specialty'], "Life Coaching")
        self.assertEqual(approved_coach['specialties'], ["Life Coaching", "Anxiety & Stress Management"])
        self.assertEqual(approved_coach['sessions_count'], 1)
        self.assertEqual(approved_coach['earnings'], "$150")
        self.assertEqual(approved_coach['rating'], "4.8")

        # Verify pending coach fields (earnings should be $0)
        pending_coach = next(c for c in results if c['id'] == str(self.coach_profile_pending.id))
        self.assertEqual(pending_coach['name'], "Karen Nelson")
        self.assertEqual(pending_coach['status'], "Pending")
        self.assertEqual(pending_coach['earnings'], "$0")
        self.assertEqual(pending_coach['sessions_count'], 0)
        self.assertEqual(pending_coach['rating'], "N/A")

    def test_list_coaches_earnings_no_cartesian_product_multiplication(self):
        """
        Verify that having multiple bookings and multiple payments does NOT cause
        a Cartesian product in the SQL query that multiplies earnings or completed sessions.
        """
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()

        # Add 2 more bookings for Robert Perry (total 3 bookings)
        BookingSession.objects.create(
            coach=self.coach_profile_approved,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule_completed,
            status='COMPLETED'
        )
        BookingSession.objects.create(
            coach=self.coach_profile_approved,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule_completed,
            status='PENDING'
        )

        # Add a 2nd payment of $100 with net_amount=$70
        ServicePayment.objects.create(
            booking=self.booking_completed,
            user=self.client_user,
            coach=self.coach_profile_approved,
            amount=100.00,
            platform_fee=30.00,
            net_amount=70.00,
            payment_method="stripe",
            transaction_id="tx_coach_test_456",
            status="SUCCEEDED",
            paid_at=now
        )

        # Total completed sessions should be 2 (out of 3 total bookings)
        # Total earnings should be: initial payment ($150) + new payment ($70) = $220
        # If Cartesian bug existed, it would have multiplied by 3 bookings -> $660!
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        approved_coach = next(c for c in response.data['results'] if c['id'] == str(self.coach_profile_approved.id))
        self.assertEqual(approved_coach['sessions_count'], 2)
        self.assertEqual(approved_coach['earnings'], "$220")

    def test_list_coaches_search(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        # Search by name
        response = self.client.get(self.list_url, {'search': 'robert'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['name'], "Robert Perry")

        # Search by email
        response = self.client.get(self.list_url, {'search': 'pending_coach'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['name'], "Karen Nelson")

    def test_list_coaches_filter_status(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        # Filter approved
        response = self.client.get(self.list_url, {'status': 'approved'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], "Approved")

        # Filter pending
        response = self.client.get(self.list_url, {'status': 'pending'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], "Pending")

        # Filter rejected
        response = self.client.get(self.list_url, {'status': 'rejected'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], "Rejected")

    def test_status_update(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        url = self.get_status_update_url(self.coach_profile_pending.id)

        # Approve pending coach
        response = self.client.patch(url, {'status': 'approved'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "Approved")

        self.coach_profile_pending.refresh_from_db()
        self.assertEqual(self.coach_profile_pending.status, CoachProfile.CoachStatus.APPROVED)

        # Reject coach
        response = self.client.patch(url, {'status': 'rejected'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "Rejected")

        self.coach_profile_pending.refresh_from_db()
        self.assertEqual(self.coach_profile_pending.status, CoachProfile.CoachStatus.REJECTED)

        # Block coach using user_id fallback with source=ai_reports
        from apps.ai.models import AIReport
        coach_report = AIReport.objects.create(
            user=self.coach_profile_pending.user,
            user_type='coach',
            message='Coach violation reported.',
            is_resolved=False
        )
        user_url = self.get_status_update_url(self.coach_profile_pending.user.id)
        response = self.client.patch(f"{user_url}?source=ai_reports", {'status': 'blocked'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "Blocked")

        self.coach_profile_pending.refresh_from_db()
        self.assertEqual(self.coach_profile_pending.status, CoachProfile.CoachStatus.BLOCKED)
        coach_report.refresh_from_db()
        self.assertTrue(coach_report.is_blocked)

        # Invalid status validation
        response = self.client.patch(url, {'status': 'invalid_status'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


    def test_coach_management_stats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.stats_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(response.data['total_coaches'], 3)
        self.assertEqual(response.data['pending_approval'], 1)
        self.assertEqual(response.data['featured_slots'], 1)
        self.assertEqual(response.data['average_rating'], 1.6)

    def test_onboarding_options_view(self):
        url = reverse('onboarding-options')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("coaching_styles", response.data)
        self.assertIn("expertise_areas", response.data)
        self.assertIn("expertise_levels", response.data)

        # Pre-populated counts check
        self.assertEqual(len(response.data['coaching_styles']), 5)
        self.assertEqual(len(response.data['expertise_areas']), 14)
        self.assertEqual(len(response.data['expertise_levels']), 6)

    def test_coaching_styles_admin_crud(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        list_url = reverse('dashboard-coaching-styles-list-create')

        # List
        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        initial_count = len(response.data)

        # Create
        response = self.client.post(list_url, {"name": "Mindfulness"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], "Mindfulness")
        created_id = response.data['id']

        # Delete
        delete_url = reverse('dashboard-coaching-styles-destroy', kwargs={"pk": created_id})
        response = self.client.delete(delete_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_expertise_areas_admin_crud(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        list_url = reverse('dashboard-expertise-areas-list-create')

        # List
        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        initial_count = len(response.data)

        # Create
        response = self.client.post(list_url, {"name": "Dating Strategy"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], "Dating Strategy")
        created_id = response.data['id']

        # Delete
        delete_url = reverse('dashboard-expertise-areas-destroy', kwargs={"pk": created_id})
        response = self.client.delete(delete_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_expertise_levels_admin_crud(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        list_url = reverse('dashboard-expertise-levels-list-create')

        # List
        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        initial_count = len(response.data)

        # Create
        response = self.client.post(list_url, {"name": "Master Coach"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], "Master Coach")
        created_id = response.data['id']

        # Delete
        delete_url = reverse('dashboard-expertise-levels-destroy', kwargs={"pk": created_id})
        response = self.client.delete(delete_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def get_detail_url(self, coach_profile_id):
        return reverse('dashboard-coach-detail', kwargs={'pk': coach_profile_id})

    def test_coach_detail_access_control(self):
        url = self.get_detail_url(self.coach_profile_approved.id)

        # Anonymous users denied access
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # Coach users (non-admin) denied access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.coach_token}')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin users allowed access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_get_coach_detail_approved(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = self.get_detail_url(self.coach_profile_approved.id)
        
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        self.assertEqual(data['id'], str(self.coach_profile_approved.id))
        self.assertEqual(data['name'], "Robert Perry")
        self.assertEqual(data['email'], "coach@example.com")
        self.assertEqual(data['status'], "Approved")
        self.assertEqual(data['specialties'], ["Life Coaching", "Anxiety & Stress Management"])
        self.assertEqual(float(data['per_minute_rate']), 0.00)
        self.assertEqual(float(data['per_text_rate']), 0.00)
        self.assertEqual(data['phone_number'], None)

    def test_get_coach_detail_pending(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = self.get_detail_url(self.coach_profile_pending.id)
        
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        self.assertEqual(data['id'], str(self.coach_profile_pending.id))
        self.assertEqual(data['name'], "Karen Nelson")
        self.assertEqual(data['email'], "pending_coach@example.com")
        self.assertEqual(data['status'], "Pending")
        self.assertEqual(data['specialties'], ["Divorce Support"])

    def test_get_coach_detail_non_existent(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        import uuid
        url = self.get_detail_url(uuid.uuid4())
        
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def get_reject_url(self, coach_profile_id):
        return reverse('dashboard-coaches-reject', kwargs={'pk': coach_profile_id})

    def test_coach_reject_access_control(self):
        url = self.get_reject_url(self.coach_profile_pending.id)
        payload = {"reason": "Not enough experience."}

        # Anonymous users denied access
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # Coach users (non-admin) denied access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.coach_token}')
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin users allowed access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_post_coach_reject_success(self):
        from django.core import mail
        mail.outbox = [] # reset outbox

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = self.get_reject_url(self.coach_profile_pending.id)
        payload = {"reason": "Need valid certifications."}

        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "Rejected")

        # Verify DB status update
        self.coach_profile_pending.refresh_from_db()
        self.assertEqual(self.coach_profile_pending.status, CoachProfile.CoachStatus.REJECTED)

        # Verify email was sent
        self.assertEqual(len(mail.outbox), 1)
        sent_email = mail.outbox[0]
        self.assertEqual(sent_email.subject, "Coach Application Rejected")
        self.assertIn("Need valid certifications.", sent_email.body)
        self.assertEqual(sent_email.to, ["pending_coach@example.com"])

    def test_post_coach_reject_invalid(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = self.get_reject_url(self.coach_profile_pending.id)

        # Missing reason
        response = self.client.post(url, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("reason", response.data)

        # Empty reason
        response = self.client.post(url, {"reason": ""})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("reason", response.data)

    def test_post_coach_reject_non_existent(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        import uuid
        url = self.get_reject_url(uuid.uuid4())
        payload = {"reason": "Non-existent coach."}

        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_post_coach_reject_already_approved(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = self.get_reject_url(self.coach_profile_approved.id)
        payload = {"reason": "Changing my mind."}

        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], "Cannot reject a coach who is already approved.")

    def test_post_coach_reject_already_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = self.get_reject_url(self.coach_profile_rejected.id)
        payload = {"reason": "Double reject."}

        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], "Cannot reject a coach who is already rejected.")

    def get_approve_url(self, coach_profile_id):
        return reverse('dashboard-coaches-approve', kwargs={'pk': coach_profile_id})

    def test_coach_approve_access_control(self):
        url = self.get_approve_url(self.coach_profile_pending.id)

        # Anonymous users denied access
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # Coach users (non-admin) denied access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.coach_token}')
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin users allowed access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_post_coach_approve_success(self):
        from django.core import mail
        mail.outbox = [] # reset outbox

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = self.get_approve_url(self.coach_profile_pending.id)

        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "Approved")

        # Verify DB status update
        self.coach_profile_pending.refresh_from_db()
        self.assertEqual(self.coach_profile_pending.status, CoachProfile.CoachStatus.APPROVED)

        # Verify email was sent
        self.assertEqual(len(mail.outbox), 1)
        sent_email = mail.outbox[0]
        self.assertEqual(sent_email.subject, "Coach Application Approved")
        self.assertIn("approved!", sent_email.body)
        self.assertEqual(sent_email.to, ["pending_coach@example.com"])

    def test_post_coach_approve_already_approved(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = self.get_approve_url(self.coach_profile_approved.id)

        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], "Cannot approve a coach who is already approved.")

    def test_post_coach_approve_non_existent(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        import uuid
        url = self.get_approve_url(uuid.uuid4())

        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_post_coach_approve_already_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = self.get_approve_url(self.coach_profile_rejected.id)

        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], "Cannot approve a coach who is already rejected.")

    def test_coach_performance_list_access_control(self):
        # Anonymous users denied access
        response = self.client.get(self.performance_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # Coach users (non-admin) denied access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.coach_token}')
        response = self.client.get(self.performance_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin users allowed access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.performance_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_coach_performance_list_data(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.performance_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('count', response.data)
        self.assertIn('results', response.data)
        self.assertEqual(response.data['count'], 3)

        results = response.data['results']
        
        # Verify Robert Perry (has active subscription, 1 completed session, $150 earnings)
        robert = next(c for c in results if c['id'] == str(self.coach_profile_approved.id))
        self.assertEqual(robert['name'], "Robert Perry")
        self.assertEqual(robert['email'], "coach@example.com")
        self.assertEqual(robert['specialty'], "Life Coaching")
        self.assertEqual(robert['specialties'], ["Life Coaching", "Anxiety & Stress Management"])
        self.assertEqual(robert['plan'], "Elite")
        self.assertEqual(robert['sessions'], 1)
        self.assertEqual(robert['ratings'], "4.8 (10 Reviews)")
        self.assertEqual(robert['rating'], 4.8)
        self.assertEqual(robert['total_reviews'], 10)
        self.assertEqual(robert['earnings'], "$150")
        self.assertEqual(robert['total_earnings'], 150.0)

        # Verify Karen Nelson (pending, no subscription -> Free, 0 sessions, $0 earnings)
        karen = next(c for c in results if c['id'] == str(self.coach_profile_pending.id))
        self.assertEqual(karen['name'], "Karen Nelson")
        self.assertEqual(karen['email'], "pending_coach@example.com")
        self.assertEqual(karen['specialty'], "Divorce Support")
        self.assertEqual(karen['plan'], "Free")
        self.assertEqual(karen['sessions'], 0)
        self.assertEqual(karen['ratings'], "0.0 (0 Reviews)")
        self.assertEqual(karen['rating'], 0.0)
        self.assertEqual(karen['total_reviews'], 0)
        self.assertEqual(karen['earnings'], "$0")
        self.assertEqual(karen['total_earnings'], 0.0)

    def test_coach_performance_list_search_and_plan_filter(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        # Search by coach name
        response = self.client.get(self.performance_url, {'search': 'robert'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['name'], "Robert Perry")

        # Filter by plan = Elite
        response = self.client.get(self.performance_url, {'plan': 'Elite'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['name'], "Robert Perry")

        # Filter by plan = Free
        response = self.client.get(self.performance_url, {'plan': 'Free'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_coach_performance_list_ordering(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        # Order by sessions descending
        response = self.client.get(self.performance_url, {'ordering': '-sessions'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['results'][0]['name'], "Robert Perry")

        # Order by earnings descending
        response = self.client.get(self.performance_url, {'ordering': '-earnings'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['results'][0]['name'], "Robert Perry")


class DashboardPlanManagementTests(APITestCase):
    def setUp(self):
        # Create an admin user
        self.admin = User.objects.create_user(
            email="admin_plan@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        # Create a normal user
        self.user = User.objects.create_user(
            email="user_plan@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.user_token = str(AccessToken.for_user(self.user))

        # Create plans
        self.user_plan = Plan.objects.create(
            name="Basic User Plan",
            price=19.99,
            currency="USD",
            type=Plan.PlanType.USER,
            duration_days=30,
            features=[
                {"feature_name": "Feature 1", "name": "Feature 1", "uses_limit": None, "is_active": True},
                {"feature_name": "Feature 2", "name": "Feature 2", "uses_limit": 5, "is_active": True}
            ],
            is_active=True,
            billing_cycle=Plan.BillingCycle.MONTHLY
        )

        self.coach_plan = Plan.objects.create(
            name="Premium Coach Plan",
            price=99.99,
            currency="USD",
            type=Plan.PlanType.COACH,
            duration_days=365,
            features=[
                {"feature_name": "Feature A", "name": "Feature A", "uses_limit": 100, "is_active": True},
                {"feature_name": "Feature B", "name": "Feature B", "uses_limit": None, "is_active": True}
            ],
            is_active=True,
            billing_cycle=Plan.BillingCycle.YEARLY
        )

    def test_list_plans_by_type_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'user'})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['name'], "Basic User Plan")
        self.assertEqual(response.data[0]['features'][0]['feature_name'], "Feature 1")

        url_coach = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'coach'})
        response_coach = self.client.get(url_coach)
        self.assertEqual(response_coach.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response_coach.data), 1)
        self.assertEqual(response_coach.data[0]['name'], "Premium Coach Plan")

    def test_list_plans_by_type_unauthorized_user(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.user_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'user'})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_plans_invalid_type(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'invalid_type'})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_plan_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'user'})
        payload = {
            "name": "Standard User Plan",
            "price": 29.99,
            "currency": "USD",
            "features": [
                {
                    "feature_name": "Journal Entries",
                    "uses_limit": 10,
                    "is_active": True
                },
                {
                    "name": "Group Joining",
                    "is_active": False
                }
            ],
            "is_active": True,
            "billing_cycle": "MONTHLY"
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], "Standard User Plan")
        self.assertEqual(response.data['type'], Plan.PlanType.USER)
        self.assertNotIn('duration_days', response.data)
        self.assertEqual(len(response.data['features']), 2)
        self.assertEqual(response.data['features'][0]['feature_name'], "Journal Entries")
        self.assertEqual(response.data['features'][0]['uses_limit'], 10)
        self.assertTrue(response.data['features'][0]['is_active'])
        # Group Joining had uses_limit missing
        self.assertEqual(response.data['features'][1]['feature_name'], "Group Joining")
        self.assertIsNone(response.data['features'][1]['uses_limit'])
        self.assertFalse(response.data['features'][1]['is_active'])
        
        # Verify duration_days in database is 30
        created_plan = Plan.objects.get(name="Standard User Plan")
        self.assertEqual(created_plan.duration_days, 30)

        # Verify creating a YEARLY plan sets duration_days to 365
        url_coach = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'coach'})
        payload_yearly = {
            "name": "Premium Coach Annual Plan",
            "price": 999.99,
            "currency": "USD",
            "features": [{"feature_name": "Cold Start Messages", "is_active": True}],
            "product_ids": {
                "ios": "com.coachpearl.coach.annual",
                "android": "com.coachpearl.coach.annual"
            },
            "is_active": True,
            "billing_cycle": "YEARLY"
        }
        response = self.client.post(url_coach, payload_yearly, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['product_ids']['ios'], "com.coachpearl.coach.annual")
        created_yearly_plan = Plan.objects.get(name="Premium Coach Annual Plan")
        self.assertEqual(created_yearly_plan.duration_days, 365)
        self.assertEqual(created_yearly_plan.product_ids['ios'], "com.coachpearl.coach.annual")

    def test_create_plan_new_billing_cycles(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'user'})

        cycles_to_test = [
            ("Weekly Plan", "WEEKLY", 7),
            ("Bi-Weekly Plan", "bi weekly", 14),
            ("3 Months Plan", "3 months", 90),
            ("6 Months Plan", "6_months", 180),
        ]

        for plan_name, cycle_input, expected_days in cycles_to_test:
            payload = {
                "name": plan_name,
                "price": 49.99,
                "currency": "USD",
                "features": [{"feature_name": "Daily Wisdom", "is_active": True}],
                "is_active": True,
                "billing_cycle": cycle_input
            }
            response = self.client.post(url, payload, format='json')
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
            created_plan = Plan.objects.get(name=plan_name)
            self.assertEqual(created_plan.duration_days, expected_days)

    def test_create_plan_invalid_product_ids_validation(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'user'})
        payload = {
            "name": "Invalid Product IDs Plan",
            "price": 29.99,
            "currency": "USD",
            "features": [{"feature_name": "Daily Wisdom"}],
            "product_ids": "invalid_string"
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('product_ids', response.data)

    def test_create_plan_invalid_type(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'invalid'})
        payload = {
            "name": "Standard User Plan",
            "price": 29.99,
            "currency": "USD",
            "features": [{"feature_name": "Daily Wisdom"}]
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_plan_invalid_features_validation(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'user'})

        # 1. Features not a list (string)
        payload_str = {
            "name": "Invalid Plan",
            "price": 10.00,
            "currency": "USD",
            "features": "not-a-list"
        }
        res1 = self.client.post(url, payload_str, format='json')
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Features with string item instead of object
        payload_str_item = {
            "name": "Invalid Plan",
            "price": 10.00,
            "currency": "USD",
            "features": ["String Feature"]
        }
        res2 = self.client.post(url, payload_str_item, format='json')
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

        # 3. Features with missing feature_name
        payload_no_name = {
            "name": "Invalid Plan",
            "price": 10.00,
            "currency": "USD",
            "features": [{"uses_limit": 5, "is_active": True}]
        }
        res3 = self.client.post(url, payload_no_name, format='json')
        self.assertEqual(res3.status_code, status.HTTP_400_BAD_REQUEST)

        # 4. Features with negative uses_limit < -1
        payload_neg_limit = {
            "name": "Invalid Plan",
            "price": 10.00,
            "currency": "USD",
            "features": [{"feature_name": "Journal Entries", "uses_limit": -2}]
        }
        res4 = self.client.post(url, payload_neg_limit, format='json')
        self.assertEqual(res4.status_code, status.HTTP_400_BAD_REQUEST)

        # 5. Features with uses_limit = -1 (valid unlimited uses)
        payload_unlimited = {
            "name": "Unlimited Plan",
            "price": 99.00,
            "currency": "USD",
            "billing_cycle": "MONTHLY",
            "features": [{"feature_name": "Journal Entries", "uses_limit": -1, "is_active": True}]
        }
        res5 = self.client.post(url, payload_unlimited, format='json')
        self.assertEqual(res5.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res5.data['features'][0]['uses_limit'], -1)
        res5 = self.client.post(url, payload_unlimited, format='json')
        self.assertEqual(res5.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res5.data['features'][0]['uses_limit'], -1)

    def test_retrieve_plan_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-detail', kwargs={'plan_type': 'user', 'pk': self.user_plan.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], "Basic User Plan")
        self.assertNotIn('duration_days', response.data)
        self.assertEqual(response.data['features'][0]['feature_name'], "Feature 1")

    def test_retrieve_plan_wrong_type_404(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        # Querying a user plan using the coach plan type endpoint
        url = reverse('dashboard-plans-detail', kwargs={'plan_type': 'coach', 'pk': self.user_plan.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_plan_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-detail', kwargs={'plan_type': 'user', 'pk': self.user_plan.id})
        payload = {
            "name": "Updated Basic User Plan",
            "price": 24.99,
            "currency": "USD",
            "features": [
                {"feature_name": "Journal Entries", "uses_limit": 5, "is_active": True},
                {"name": "Group Joining", "is_active": True},
                {"feature_name": "Daily Wisdom", "is_active": False}
            ],
            "product_ids": {
                "ios": "com.coachpearl.user.yearly",
                "android": "com.coachpearl.user.yearly"
            },
            "is_active": True,
            "billing_cycle": "YEARLY"  # Update billing cycle to YEARLY
        }
        response = self.client.put(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], "Updated Basic User Plan")
        self.assertEqual(float(response.data['price']), 24.99)
        self.assertNotIn('duration_days', response.data)
        self.assertEqual(len(response.data['features']), 3)
        self.assertEqual(response.data['features'][1]['feature_name'], "Group Joining")
        self.assertIsNone(response.data['features'][1]['uses_limit'])
        self.assertEqual(response.data['product_ids']['ios'], "com.coachpearl.user.yearly")
        
        self.user_plan.refresh_from_db()
        self.assertEqual(self.user_plan.name, "Updated Basic User Plan")
        self.assertEqual(self.user_plan.billing_cycle, "YEARLY")
        self.assertEqual(self.user_plan.duration_days, 365)  # Verify duration_days updated to 365
        self.assertEqual(self.user_plan.product_ids['ios'], "com.coachpearl.user.yearly")

    def test_create_plan_feature_cross_type_validation_error(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url_user = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'user'})
        payload_invalid_for_user = {
            "name": "Invalid User Plan",
            "price": 10.00,
            "currency": "USD",
            "features": [{"feature_name": "Cold Start Messages", "uses_limit": 5, "is_active": True}]
        }
        res_user = self.client.post(url_user, payload_invalid_for_user, format='json')
        self.assertEqual(res_user.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("features", res_user.data)

        url_coach = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'coach'})
        payload_invalid_for_coach = {
            "name": "Invalid Coach Plan",
            "price": 10.00,
            "currency": "USD",
            "features": [{"feature_name": "Daily Wisdom", "is_active": True}]
        }
        res_coach = self.client.post(url_coach, payload_invalid_for_coach, format='json')
        self.assertEqual(res_coach.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("features", res_coach.data)

    def test_create_plan_duplicate_features_error(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'user'})
        payload_dup = {
            "name": "Duplicate Feature Plan",
            "price": 10.00,
            "currency": "USD",
            "features": [
                {"feature_name": "Journal Entries", "uses_limit": 5, "is_active": True},
                {"feature_name": "Journal Entries", "uses_limit": 10, "is_active": True}
            ]
        }
        res = self.client.post(url, payload_dup, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("features", res.data)

    def test_create_plan_daily_wisdom_rejects_uses_limit(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-list-create', kwargs={'plan_type': 'user'})
        payload = {
            "name": "Invalid Daily Wisdom Plan",
            "price": 10.00,
            "currency": "USD",
            "features": [
                {"feature_name": "Daily Wisdom", "uses_limit": 10, "is_active": True}
            ]
        }
        res = self.client.post(url, payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("features", res.data)

    def test_dashboard_plan_features_endpoint(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url_user = reverse('dashboard-plans-features', kwargs={'plan_type': 'user'})
        res_user = self.client.get(url_user)
        self.assertEqual(res_user.status_code, status.HTTP_200_OK)
        user_keys = [f['feature_key'] for f in res_user.data]
        self.assertIn("daily_wisdom", user_keys)
        self.assertIn("journal_entries", user_keys)
        self.assertIn("group_joining", user_keys)

        url_coach = reverse('dashboard-plans-features', kwargs={'plan_type': 'coach'})
        res_coach = self.client.get(url_coach)
        self.assertEqual(res_coach.status_code, status.HTTP_200_OK)
        coach_keys = [f['feature_key'] for f in res_coach.data]
        self.assertIn("group_joining", coach_keys)
        self.assertIn("cold_start_messages", coach_keys)
        self.assertIn("earnings_payouts", coach_keys)

    def test_update_plan_wrong_type_404(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-detail', kwargs={'plan_type': 'coach', 'pk': self.user_plan.id})
        payload = {"name": "Updated"}
        response = self.client.patch(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_plan_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-detail', kwargs={'plan_type': 'user', 'pk': self.user_plan.id})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Plan.objects.filter(id=self.user_plan.id).exists())

    def test_delete_plan_wrong_type_404(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-plans-detail', kwargs={'plan_type': 'coach', 'pk': self.user_plan.id})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Plan.objects.filter(id=self.user_plan.id).exists())


from apps.main.models import SiteSetting
from apps.finance.models import Subscription

class DashboardSettingsTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin_settings@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        self.user = User.objects.create_user(
            email="user_settings@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.user_token = str(AccessToken.for_user(self.user))

        self.site_setting = SiteSetting.get_settings()
        self.site_setting.session_commision = 15.50
        self.site_setting.call_commission_percentage = 10.00
        self.site_setting.text_commission_percentage = 5.00
        self.site_setting.save()

        self.plan = Plan.objects.create(
            name="Pro User Plan",
            price=29.99,
            currency="USD",
            type=Plan.PlanType.USER,
            duration_days=30,
            features=["Feature A"],
            is_active=True,
            billing_cycle=Plan.BillingCycle.MONTHLY
        )

        self.active_sub = Subscription.objects.create(
            user=self.user,
            plan=self.plan,
            status=Subscription.SubscriptionStatus.ACTIVE,
            transaction_id="sub_test_123",
            starts_at=timezone.now(),
            ends_at=timezone.now() + timedelta(days=30)
        )

        self.settings_url = reverse('dashboard-settings')

    def test_get_dashboard_settings_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.settings_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['session_commission'], "15.50")
        self.assertEqual(response.data['call_commission_percentage'], "10.00")
        self.assertEqual(response.data['text_commission_percentage'], "5.00")

        plans_data = response.data['subscription_plans']
        pro_plan_data = next(p for p in plans_data if p['id'] == str(self.plan.id))
        self.assertEqual(pro_plan_data['plan_name'], "Pro User Plan")
        self.assertEqual(pro_plan_data['active_subscriptions_last_30_days'], 1)
        self.assertEqual(pro_plan_data['revenue_last_30_days'], "29.99")

    def test_get_dashboard_settings_unauthorized(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.user_token}')
        response = self.client.get(self.settings_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_patch_dashboard_settings_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        payload = {
            "session_commission": "20.00",
            "call_commission_percentage": "12.50",
            "text_commission_percentage": "8.00"
        }
        response = self.client.patch(self.settings_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['session_commission'], "20.00")
        self.assertEqual(response.data['call_commission_percentage'], "12.50")
        self.assertEqual(response.data['text_commission_percentage'], "8.00")

        self.site_setting.refresh_from_db()
        self.assertEqual(self.site_setting.session_commision, 20.00)
        self.assertEqual(self.site_setting.call_commission_percentage, 12.50)
        self.assertEqual(self.site_setting.text_commission_percentage, 8.00)

    def test_site_setting_serializer(self):
        from apps.main.serializers import SiteSettingSerializer
        serializer = SiteSettingSerializer(self.site_setting)
        self.assertEqual(serializer.data['session_commission'], "15.50")
        self.assertEqual(serializer.data['call_commission_percentage'], "10.00")
        self.assertEqual(serializer.data['text_commission_percentage'], "5.00")




import tempfile
from PIL import Image
from apps.main.models import NotificationSetting, Notification

class DashboardNotificationTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin_noti@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        self.user = User.objects.create_user(
            email="user_noti@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.user_token = str(AccessToken.for_user(self.user))

        self.notification_setting = NotificationSetting.get_settings()
        self.settings_url = reverse('dashboard-notification-settings')
        self.push_url = reverse('dashboard-notifications-push')

    def test_get_notification_settings_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.settings_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['coach_message_received'])
        self.assertTrue(response.data['daily_wisdom_drop'])

    def test_patch_notification_settings_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        payload = {
            "coach_message_received": False,
            "daily_wisdom_drop": True
        }
        response = self.client.patch(self.settings_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['coach_message_received'])

        self.notification_setting.refresh_from_db()
        self.assertFalse(self.notification_setting.coach_message_received)

    def test_notification_settings_unauthorized(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.user_token}')
        response = self.client.get(self.settings_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_create_push_notification_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        
        image = Image.new('RGB', (100, 100), color='blue')
        tmp_file = tempfile.NamedTemporaryFile(suffix='.jpg')
        image.save(tmp_file, 'JPEG')
        tmp_file.seek(0)

        payload = {
            "title": "Special Offer",
            "description": "We believe this offer will provide you with the best value.",
            "poster": tmp_file
        }
        response = self.client.post(self.push_url, payload, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], "Special Offer")
        self.assertEqual(response.data['description'], "We believe this offer will provide you with the best value.")
        self.assertIn("notification_posters", response.data['poster'])

        push_entry = Notification.objects.get(id=response.data['id'])
        self.assertEqual(push_entry.type, 'PUSH')
        self.assertEqual(push_entry.created_by, self.admin)
        self.assertIsNone(push_entry.user)

        # Verify individual notification was created for non-admin user
        user_notif = Notification.objects.filter(user=self.user, type='PUSH').first()
        self.assertIsNotNone(user_notif)
        self.assertEqual(user_notif.title, "Special Offer")
        self.assertEqual(user_notif.body, "We believe this offer will provide you with the best value.")
        self.assertFalse(user_notif.is_read)

        # Verify admin user does not have a notification
        self.assertFalse(Notification.objects.filter(user=self.admin).exists())

    def test_list_push_notifications_admin_success(self):
        Notification.objects.create(
            created_by=self.admin,
            title="Push 1",
            body="Content 1",
            type="PUSH"
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.push_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data['results'] if 'results' in response.data else response.data
        self.assertTrue(len(results) >= 1)


class DashboardMarketAnalyticsTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        self.user_client = User.objects.create_user(
            email="user@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.user_token = str(AccessToken.for_user(self.user_client))

        # Setup 2 users with profiles and onboardings
        self.user1 = User.objects.create_user(
            email="user1@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.profile1 = UserProfile.objects.create(
            user=self.user1,
            full_name="User One",
            gender=UserProfile.Genders.MALE,
            age_group=UserProfile.AgeGroups.AGE_18_24
        )
        Onboarding.objects.create(
            user_profile=self.profile1,
            emotional_state=EmotionalState.CRISIS
        )

        self.user2 = User.objects.create_user(
            email="user2@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.profile2 = UserProfile.objects.create(
            user=self.user2,
            full_name="User Two",
            gender=UserProfile.Genders.FEMALE,
            age_group=UserProfile.AgeGroups.AGE_25_34
        )
        Onboarding.objects.create(
            user_profile=self.profile2,
            emotional_state=EmotionalState.FRAGILE
        )

        # Setup coaches with locations
        locations = ["New York, USA", "London, UK", "Paris, France", "Tokyo, Japan", "Sydney, Australia", "Berlin, Germany", "Toronto, Canada", "Madrid, Spain"]
        for i, loc in enumerate(locations):
            coach_u = User.objects.create_user(
                email=f"coach{i}@example.com",
                password="Password@123",
                role=User.Roles.COACH
            )
            CoachProfile.objects.create(
                user=coach_u,
                name=f"Coach {i}",
                location=loc
            )

        # Setup booking session
        coach_profile = CoachProfile.objects.first()
        service = Service.objects.create(
            coach=coach_profile,
            title="Session 1",
            duration=30,
            price=100.00
        )
        schedule = Schedule.objects.create(
            coach=coach_profile,
            title="Slot",
            start_time=timezone.now(),
            end_time=timezone.now() + timedelta(minutes=30)
        )
        BookingSession.objects.create(
            coach=coach_profile,
            user=self.user1,
            service=service,
            schedule=schedule,
            status='COMPLETED'
        )

        ServicePayment.objects.create(
            booking=BookingSession.objects.first(),
            user=self.user1,
            coach=coach_profile,
            amount=100.00,
            payment_method="stripe",
            transaction_id="tx_rev_test_123",
            status="SUCCEEDED",
            paid_at=timezone.now()
        )

        self.stats_url = reverse('dashboard-market-analytics-stats')
        self.user_analytics_url = reverse('dashboard-market-analytics-user')
        self.coach_analytics_url = reverse('dashboard-market-analytics-coach')
        self.growth_url = reverse('dashboard-market-analytics-growth')
        self.revenue_trend_url = reverse('dashboard-market-analytics-revenue-trend')
        self.analytics_stats_url = reverse('dashboard-market-analytics-overview-stats')

    def test_access_control(self):
        # Unauthenticated access
        self.assertEqual(self.client.get(self.stats_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(self.user_analytics_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(self.coach_analytics_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(self.growth_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(self.revenue_trend_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(self.analytics_stats_url).status_code, status.HTTP_401_UNAUTHORIZED)

        # Non-admin access
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.user_token}')
        self.assertEqual(self.client.get(self.stats_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.user_analytics_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.coach_analytics_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.growth_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.revenue_trend_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.analytics_stats_url).status_code, status.HTTP_403_FORBIDDEN)

    def test_market_analytics_stats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.stats_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        self.assertIn('total_users', data)
        self.assertIn('total_coaches', data)
        self.assertIn('avg_session_per_user', data)
        self.assertIn('percent_in_crisis_mode', data)
        
        self.assertEqual(data['total_users'], 3)  # user_client, user1, user2
        self.assertEqual(data['total_coaches'], 8)
        self.assertEqual(data['avg_session_per_user'], 0.33)  # 1 session / 3 users = 0.33
        self.assertEqual(data['percent_in_crisis_mode'], 33.33)  # 1 crisis / 3 users = 33.33%

    def test_market_analytics_user(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.user_analytics_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        self.assertIn('age_groups', data)
        self.assertIn('genders', data)
        self.assertIn('emotional_states', data)

        # Check gender counts
        male_item = next(item for item in data['genders'] if item['label'] == 'Male')
        female_item = next(item for item in data['genders'] if item['label'] == 'Female')
        self.assertEqual(male_item['count'], 1)
        self.assertEqual(female_item['count'], 1)

        # Check crisis count
        crisis_item = next(item for item in data['emotional_states'] if item['label'] == "I'm in crisis mode")
        self.assertEqual(crisis_item['count'], 1)

    def test_market_analytics_coach(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.coach_analytics_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        self.assertIn('locations', data)
        locations = data['locations']
        
        # 8 locations total -> top 6 locations + 1 'Other' category = 7 total items
        self.assertEqual(len(locations), 7)
        
        other_item = next((item for item in locations if item['location'] == 'Other'), None)
        self.assertIsNotNone(other_item)
        self.assertEqual(other_item['count'], 2)
        self.assertEqual(other_item['percentage'], 25.0)

    def test_market_analytics_growth_default_6_months(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.growth_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        # Verify 6 months returned
        self.assertEqual(len(data), 6)

        # Current month should have 3 users (user_client, user1, user2) and 8 coaches
        now = timezone.now()
        import calendar
        current_month_key = f"{calendar.month_name[now.month]} {now.year}"
        self.assertIn(current_month_key, data)
        self.assertEqual(data[current_month_key]['user'], 3)
        self.assertEqual(data[current_month_key]['coach'], 8)
        self.assertEqual(data[current_month_key]['users'], 3)
        self.assertEqual(data[current_month_key]['coaches'], 8)

    def test_market_analytics_growth_custom_date_range(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.growth_url, {
            'start_month': 1,
            'start_year': 2026,
            'end_month': 3,
            'end_year': 2026
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        self.assertEqual(len(data), 3)
        self.assertIn("January 2026", data)
        self.assertIn("February 2026", data)
        self.assertIn("March 2026", data)
        self.assertEqual(data["January 2026"]['user'], 0)
        self.assertEqual(data["January 2026"]['coach'], 0)

    def test_market_analytics_growth_validation_errors(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        
        # Start after end
        response = self.client.get(self.growth_url, {
            'start_month': 8,
            'start_year': 2026,
            'end_month': 4,
            'end_year': 2026
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid month
        response = self.client.get(self.growth_url, {'start_month': 13})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_market_analytics_revenue_trend_default_6_months(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.revenue_trend_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        self.assertEqual(len(data), 6)

        now = timezone.now()
        import calendar
        current_month_key = f"{calendar.month_name[now.month]} {now.year}"
        self.assertIn(current_month_key, data)
        self.assertEqual(data[current_month_key]['revenue'], 100.0)
        self.assertEqual(data[current_month_key]['total_revenue'], 100.0)
        self.assertEqual(data[current_month_key]['revenue_display'], "$100")
        self.assertEqual(data[current_month_key]['service_revenue'], 100.0)

    def test_market_analytics_revenue_trend_custom_date_range(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.revenue_trend_url, {
            'start_month': 1,
            'start_year': 2026,
            'end_month': 3,
            'end_year': 2026
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        self.assertEqual(len(data), 3)
        self.assertIn("January 2026", data)
        self.assertIn("February 2026", data)
        self.assertIn("March 2026", data)
        self.assertEqual(data["January 2026"]['revenue'], 0.0)
        self.assertEqual(data["January 2026"]['revenue_display'], "$0")

    def test_market_analytics_revenue_trend_validation_errors(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        
        # Start after end
        response = self.client.get(self.revenue_trend_url, {
            'start_month': 8,
            'start_year': 2026,
            'end_month': 4,
            'end_year': 2026
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid month
        response = self.client.get(self.revenue_trend_url, {'start_month': 0})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_market_analytics_overview_stats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.analytics_stats_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.data
        self.assertIn('total_users', data)
        self.assertEqual(data['total_users'], 3)
        self.assertIn('signups', data)
        self.assertEqual(data['signups'], 3)
        self.assertIn('onboardings', data)
        self.assertEqual(data['onboardings'], 2)
        self.assertIn('started_no_contact_timer', data)
        self.assertEqual(data['started_no_contact_timer'], 0)
        self.assertIn('contacted_coach', data)
        self.assertEqual(data['contacted_coach'], 1)
        self.assertIn('last_month', data)
        self.assertIn('active_users', data)
        self.assertIn('top_coaches', data)

        # Verify last month metrics
        last_month = data['last_month']
        self.assertIn('user_growth_percentage', last_month)
        self.assertIn('revenue_growth_percentage', last_month)
        self.assertIn('inactive_user_percentage', last_month)
        self.assertIn('conversion_rate_percentage', last_month)
        self.assertIn('active_user_count', last_month)

        # Verify active users breakdown
        active_users = data['active_users']
        self.assertIn('daily', active_users)
        self.assertIn('weekly', active_users)
        self.assertIn('monthly', active_users)

        # Verify top coaches
        top_coaches = data['top_coaches']
        self.assertTrue(len(top_coaches) <= 3)
        if len(top_coaches) > 0:
            first_coach = top_coaches[0]
            self.assertIn('name', first_coach)
            self.assertIn('rating', first_coach)
            self.assertIn('sessions', first_coach)
            self.assertIn('sessions_display', first_coach)
            self.assertIn('earnings', first_coach)
            self.assertIn('earnings_display', first_coach)
            self.assertIn('rank', first_coach)
            self.assertIn('rank_display', first_coach)
            self.assertEqual(first_coach['rank'], 1)
            self.assertEqual(first_coach['rank_display'], "1st")



class DashboardReportListViewTests(APITestCase):
    def setUp(self):
        # Admin user
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        # Coach user
        self.coach = User.objects.create_user(
            email="coach@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_token = str(AccessToken.for_user(self.coach))

        # Normal users
        self.user1 = User.objects.create_user(
            email="reporter1@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.profile1, _ = UserProfile.objects.get_or_create(user=self.user1)
        self.profile1.full_name = "Reporter One"
        self.profile1.save()

        self.user2 = User.objects.create_user(
            email="spammer@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.profile2, _ = UserProfile.objects.get_or_create(user=self.user2)
        self.profile2.full_name = "Bad Spammer"
        self.profile2.save()

        self.user3 = User.objects.create_user(
            email="reporter2@example.com",
            password="Password@123",
            role=User.Roles.USER
        )

        # Reports
        self.report_pending1 = Report.objects.create(
            reporter=self.user1,
            reported_user=self.user2,
            reason="Harassment",
            details="Sent inappropriate direct messages repeatedly.",
            status="PENDING"
        )

        self.report_pending2 = Report.objects.create(
            reporter=self.user3,
            reported_user=self.user2,
            reason="Spamming",
            details="Posting spam links in group chat.",
            status="PENDING"
        )

        self.report_resolved = Report.objects.create(
            reporter=self.user1,
            reported_user=self.user3,
            reason="Inappropriate language",
            details="Used vulgar language.",
            status="RESOLVED"
        )

        self.reports_url = reverse('dashboard-reports-list')

    def test_access_control(self):
        # Unauthenticated -> 401
        response = self.client.get(self.reports_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # Coach user -> 403
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.coach_token}')
        response = self.client.get(self.reports_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin user -> 200
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.reports_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_reports_pagination(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.reports_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(response.data['count'], 3)
        self.assertEqual(response.data['all_reports_count'], 3)
        self.assertEqual(response.data['pending_count'], 2)
        self.assertEqual(response.data['resolved_count'], 1)
        results = response.data['results']
        self.assertEqual(len(results), 3)

        # Check fields of serialized report
        first_report = results[0]
        self.assertIn('id', first_report)
        self.assertIn('reporter', first_report)
        self.assertIn('reported_user', first_report)
        self.assertIn('reason', first_report)
        self.assertIn('details', first_report)
        self.assertIn('status', first_report)
        self.assertIn('created_at', first_report)
        self.assertEqual(first_report['reporter']['full_name'], "Reporter One")
        self.assertEqual(first_report['reporter']['email'], "reporter1@example.com")

    def test_list_reports_status_filter(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        # Filter status=pending
        response = self.client.get(self.reports_url, {'status': 'pending'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        for r in response.data['results']:
            self.assertEqual(r['status'], "Pending")

        # Filter status=resolved
        response = self.client.get(self.reports_url, {'status': 'resolved'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], "Resolved")

        # Filter invalid status -> 400 Bad Request
        response = self.client.get(self.reports_url, {'status': 'invalid_status'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_reports_search(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        # Search by reason
        response = self.client.get(self.reports_url, {'search': 'harassment'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['reason'], "Harassment")

        # Search by reported user email
        response = self.client.get(self.reports_url, {'search': 'spammer@example.com'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

        # Search by reporter full_name
        response = self.client.get(self.reports_url, {'search': 'Reporter One'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_filter_and_search_by_target_source_and_id(self):
        post_target_id = "post-uuid-1234"
        Report.objects.create(
            reporter=self.user1,
            reported_user=self.user2,
            target_source="POST",
            target_id=post_target_id,
            reason="Abusive post",
            status="PENDING"
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        # Filter by target_source
        res_filter = self.client.get(self.reports_url, {'target_source': 'POST'})
        self.assertEqual(res_filter.status_code, status.HTTP_200_OK)
        self.assertEqual(res_filter.data['count'], 1)
        self.assertEqual(res_filter.data['results'][0]['target_source'], "POST")
        self.assertEqual(res_filter.data['results'][0]['target_id'], post_target_id)

        # Search by target_id
        res_search = self.client.get(self.reports_url, {'search': 'post-uuid-1234'})
        self.assertEqual(res_search.status_code, status.HTTP_200_OK)
        self.assertEqual(res_search.data['count'], 1)
        self.assertEqual(res_search.data['results'][0]['target_id'], post_target_id)

    def test_get_single_report_detail(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        detail_url = reverse('dashboard-reports-detail', kwargs={'pk': self.report_pending1.pk})
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(self.report_pending1.pk))
        self.assertEqual(response.data['reason'], "Harassment")
        self.assertEqual(response.data['status'], "Pending")

    def test_resolve_report(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        resolve_url = reverse('dashboard-reports-resolve', kwargs={'pk': self.report_pending1.pk})
        payload = {"resolution_message": "User warned and temporary restriction applied."}
        response = self.client.post(resolve_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['detail'], "Report resolved successfully.")
        self.assertEqual(response.data['report']['status'], "Resolved")
        self.assertEqual(response.data['report']['resolution_message'], "User warned and temporary restriction applied.")

        # Verify database state
        self.report_pending1.refresh_from_db()
        self.assertEqual(self.report_pending1.status, "RESOLVED")
        self.assertEqual(self.report_pending1.resolution_message, "User warned and temporary restriction applied.")
        self.assertIsNotNone(self.report_pending1.resolved_at)


class DashboardPayoutAPITests(APITestCase):
    def setUp(self):
        # Admin user
        self.admin = User.objects.create_superuser(
            email="admin_payout@example.com",
            password="adminpassword123",
            role="admin"
        )
        refresh = RefreshToken.for_user(self.admin)
        self.admin_token = str(refresh.access_token)

        # Coach user
        self.coach_user = User.objects.create_user(
            email="coach_payout_dash@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Dashboard Payout"
        )
        self.stripe_account = CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_dash_payout_123",
            details_submitted=True,
            charges_enabled=True,
            payouts_enabled=True,
            status=CoachStripeAccount.AccountStatus.ACTIVE
        )
        self.wallet = CoachWallet.objects.create(
            coach=self.coach_profile,
            pending_balance=Decimal('0.00'),
            withdrawable_balance=Decimal('200.00')
        )

        self.payout_pending = PayoutRequest.objects.create(
            coach=self.coach_profile,
            amount=Decimal('100.00'),
            currency='USD',
            status=PayoutRequest.PayoutStatus.PENDING
        )
        self.payout_approved = PayoutRequest.objects.create(
            coach=self.coach_profile,
            amount=Decimal('50.00'),
            currency='USD',
            status=PayoutRequest.PayoutStatus.APPROVED,
            stripe_transfer_id="tr_prev_approved_123"
        )

        self.payouts_list_url = reverse('dashboard-payouts-list')
        self.payout_detail_url = reverse('dashboard-payouts-detail', kwargs={'pk': self.payout_pending.pk})
        self.payout_approve_url = reverse('dashboard-payouts-approve', kwargs={'pk': self.payout_pending.pk})
        self.payout_reject_url = reverse('dashboard-payouts-reject', kwargs={'pk': self.payout_pending.pk})

    def test_list_payouts_unauthenticated_forbidden(self):
        response = self.client.get(self.payouts_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_payouts_authenticated_admin_returns_summary_stats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payouts_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        self.assertIn('summary_stats', response.data)
        stats = response.data['summary_stats']
        self.assertEqual(stats['total_count'], 2)
        self.assertEqual(stats['pending_count'], 1)
        self.assertEqual(stats['pending_amount'], "100.00")
        self.assertEqual(stats['approved_count'], 1)
        self.assertEqual(stats['approved_amount'], "50.00")

    def test_list_payouts_filter_by_status(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payouts_list_url, {'status': 'PENDING'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], 'PENDING')

    def test_list_payouts_search(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payouts_list_url, {'search': 'prev_approved'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], 'APPROVED')

    def test_list_payouts_pagination(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payouts_list_url, {'page_size': 1})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['count'], 2)
        self.assertIsNotNone(response.data['next'])

    def test_list_payouts_date_range_filter(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        today_str = timezone.now().date().isoformat()
        response = self.client.get(self.payouts_list_url, {'start_date': today_str, 'end_date': today_str})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_get_payout_detail(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payout_detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(self.payout_pending.pk))
        self.assertEqual(response.data['amount'], "100.00")
        self.assertEqual(response.data['coach']['name'], "Coach Dashboard Payout")
        self.assertEqual(response.data['stripe_account']['account_id'], "acct_dash_payout_123")
        self.assertTrue(response.data['stripe_account']['payouts_enabled'])

    @patch('apps.dashboard.services.payout_management.get_stripe_client')
    def test_approve_payout_request(self, mock_get_stripe):
        mock_stripe = MagicMock()
        mock_transfer = MagicMock()
        mock_transfer.id = "tr_stripe_success_999"
        mock_stripe.Transfer.create.return_value = mock_transfer
        mock_get_stripe.return_value = mock_stripe

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.post(self.payout_approve_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['payout']['status'], 'APPROVED')
        self.assertEqual(response.data['payout']['stripe_transfer_id'], "tr_stripe_success_999")

        self.payout_pending.refresh_from_db()
        self.assertEqual(self.payout_pending.status, PayoutRequest.PayoutStatus.APPROVED)
        self.assertEqual(self.payout_pending.stripe_transfer_id, "tr_stripe_success_999")
        self.assertEqual(self.payout_pending.processed_by, self.admin)

        # Verify wallet deduction transaction
        tx = self.wallet.transactions.filter(transaction_type='PAYOUT_DEDUCTION').first()
        self.assertIsNotNone(tx)
        self.assertEqual(tx.amount, Decimal('-100.00'))

    def test_reject_payout_request_restores_wallet_balance(self):
        # Initial wallet balance is $200
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.post(
            self.payout_reject_url,
            {"rejection_reason": "Bank details incomplete on Stripe."},
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['payout']['status'], 'REJECTED')
        self.assertEqual(response.data['payout']['rejection_reason'], "Bank details incomplete on Stripe.")

        self.payout_pending.refresh_from_db()
        self.assertEqual(self.payout_pending.status, PayoutRequest.PayoutStatus.REJECTED)
        self.assertEqual(self.payout_pending.processed_by, self.admin)

        # Held funds ($100) are restored back to withdrawable_balance -> $200 + $100 = $300
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.withdrawable_balance, Decimal('300.00'))

        tx = self.wallet.transactions.filter(transaction_type='PAYOUT_REVERSAL').first()
        self.assertIsNotNone(tx)
        self.assertEqual(tx.amount, Decimal('100.00'))


class DashboardTransactionManagementTests(APITestCase):
    def setUp(self):
        # Admin user
        self.admin = User.objects.create_user(
            email="admin_tx@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        # Coach user 1
        self.coach_user1 = User.objects.create_user(
            email="coach_tx1@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile1 = CoachProfile.objects.create(
            user=self.coach_user1,
            name="Coach Pearl Tx"
        )
        self.wallet1 = CoachWallet.objects.create(
            coach=self.coach_profile1,
            pending_balance=Decimal('100.00'),
            withdrawable_balance=Decimal('200.00')
        )

        # Coach user 2
        self.coach_user2 = User.objects.create_user(
            email="coach_tx2@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile2 = CoachProfile.objects.create(
            user=self.coach_user2,
            name="Coach John Tx"
        )
        self.wallet2 = CoachWallet.objects.create(
            coach=self.coach_profile2,
            pending_balance=Decimal('50.00'),
            withdrawable_balance=Decimal('0.00')
        )

        # Normal client user
        self.client_user = User.objects.create_user(
            email="client_tx@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.client_profile, _ = UserProfile.objects.get_or_create(user=self.client_user)
        self.client_profile.full_name = "Client User"
        self.client_profile.save()

        # Service & Booking
        self.service1 = Service.objects.create(
            coach=self.coach_profile1,
            title="Mindfulness Coaching",
            duration=45,
            price=100.00,
            is_active=True
        )
        self.schedule1 = Schedule.objects.create(
            coach=self.coach_profile1,
            title="Morning Slot",
            start_time=timezone.now(),
            end_time=timezone.now() + timedelta(minutes=45)
        )
        self.booking1 = BookingSession.objects.create(
            coach=self.coach_profile1,
            user=self.client_user,
            service=self.service1,
            schedule=self.schedule1,
            status='CONFIRMED'
        )

        # Payout request
        self.payout_req1 = PayoutRequest.objects.create(
            coach=self.coach_profile1,
            amount=Decimal('80.00'),
            currency='USD',
            status=PayoutRequest.PayoutStatus.APPROVED,
            stripe_transfer_id="tr_dash_tx_123"
        )

        # Transactions
        self.tx1 = WalletTransaction.objects.create(
            wallet=self.wallet1,
            booking=self.booking1,
            transaction_type=WalletTransaction.TransactionType.SESSION_PENDING_CREDIT,
            gross_amount=Decimal('100.00'),
            commission_rate=Decimal('20.00'),
            commission_amount=Decimal('20.00'),
            amount=Decimal('80.00'),
            description="Pending credit for booking"
        )
        self.tx2 = WalletTransaction.objects.create(
            wallet=self.wallet1,
            booking=self.booking1,
            transaction_type=WalletTransaction.TransactionType.SESSION_AVAILABLE_RELEASE,
            gross_amount=Decimal('100.00'),
            commission_rate=Decimal('20.00'),
            commission_amount=Decimal('20.00'),
            amount=Decimal('80.00'),
            description="Released to withdrawable"
        )
        self.tx3 = WalletTransaction.objects.create(
            wallet=self.wallet1,
            payout_request=self.payout_req1,
            transaction_type=WalletTransaction.TransactionType.PAYOUT_DEDUCTION,
            gross_amount=Decimal('80.00'),
            commission_rate=Decimal('0.00'),
            commission_amount=Decimal('0.00'),
            amount=Decimal('-80.00'),
            description="Payout deduction"
        )
        self.tx4 = WalletTransaction.objects.create(
            wallet=self.wallet2,
            transaction_type=WalletTransaction.TransactionType.SESSION_PENDING_CREDIT,
            gross_amount=Decimal('50.00'),
            commission_rate=Decimal('10.00'),
            commission_amount=Decimal('5.00'),
            amount=Decimal('45.00'),
            description="Session credit coach 2"
        )

        self.transactions_url = reverse('dashboard-transactions-list')

    def test_list_transactions_unauthenticated_forbidden(self):
        response = self.client.get(self.transactions_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_transactions_non_admin_forbidden(self):
        coach_token = str(AccessToken.for_user(self.coach_user1))
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {coach_token}')
        response = self.client.get(self.transactions_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_transactions_authenticated_admin_returns_list_and_summary_stats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.transactions_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 4)
        self.assertIn('summary_stats', response.data)
        stats = response.data['summary_stats']
        self.assertEqual(stats['total_count'], 4)
        self.assertEqual(stats['total_gross_amount'], "330.00")
        self.assertEqual(stats['total_commission_amount'], "45.00")
        self.assertEqual(stats['total_net_amount'], "125.00")
        self.assertEqual(stats['total_credits_amount'], "205.00")
        self.assertEqual(stats['total_debits_amount'], "80.00")
        self.assertIn('SESSION_PENDING_CREDIT', stats['breakdown_by_type'])

        # Verify transaction item format
        first_item = response.data['results'][0]
        self.assertIn('id', first_item)
        self.assertIn('wallet_id', first_item)
        self.assertIn('coach', first_item)
        self.assertIn('transaction_type', first_item)
        self.assertIn('gross_amount', first_item)
        self.assertIn('commission_amount', first_item)
        self.assertIn('amount', first_item)

    def test_list_transactions_filter_by_transaction_type(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.transactions_url, {'transaction_type': 'PAYOUT_DEDUCTION'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['transaction_type'], 'PAYOUT_DEDUCTION')
        self.assertEqual(response.data['results'][0]['payout_request']['stripe_transfer_id'], "tr_dash_tx_123")

    def test_list_transactions_filter_by_coach_id(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.transactions_url, {'coach_id': str(self.coach_profile2.id)})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['coach']['name'], "Coach John Tx")
        self.assertEqual(response.data['summary_stats']['total_count'], 1)

    def test_list_transactions_search(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.transactions_url, {'search': 'Mindfulness'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_list_transactions_booking_details(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.transactions_url, {'transaction_type': 'SESSION_PENDING_CREDIT'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        item_with_booking = next(item for item in response.data['results'] if item['booking'] is not None)
        self.assertEqual(item_with_booking['booking']['service_title'], "Mindfulness Coaching")
        self.assertEqual(item_with_booking['booking']['client_email'], "client_tx@example.com")


class DashboardPaymentManagementTests(APITestCase):
    def setUp(self):
        # Admin user
        self.admin = User.objects.create_user(
            email="admin_pay@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        # Coach user
        self.coach_user = User.objects.create_user(
            email="coach_pay@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Pearl Pay"
        )

        # Client user
        self.client_user = User.objects.create_user(
            email="client_pay@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.client_profile, _ = UserProfile.objects.get_or_create(user=self.client_user)
        self.client_profile.full_name = "Client Pay User"
        self.client_profile.save()

        # Service & Schedule & Bookings
        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Relationship Counseling",
            duration=60,
            price=150.00,
            is_active=True
        )
        self.schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Evening Slot",
            start_time=timezone.now(),
            end_time=timezone.now() + timedelta(minutes=60)
        )
        self.booking1 = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule,
            status='CONFIRMED'
        )
        self.booking2 = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.client_user,
            service=self.service,
            schedule=self.schedule,
            status='PENDING'
        )

        # ServicePayments
        self.payment1 = ServicePayment.objects.create(
            booking=self.booking1,
            user=self.client_user,
            coach=self.coach_profile,
            amount=Decimal('150.00'),
            commission_rate=Decimal('20.00'),
            platform_fee=Decimal('30.00'),
            net_amount=Decimal('120.00'),
            currency='USD',
            payment_method='stripe',
            transaction_id="tx_pay_succ_123",
            status='SUCCEEDED',
            paid_at=timezone.now()
        )
        self.payment2 = ServicePayment.objects.create(
            booking=self.booking2,
            user=self.client_user,
            coach=self.coach_profile,
            amount=Decimal('150.00'),
            commission_rate=Decimal('20.00'),
            platform_fee=Decimal('30.00'),
            net_amount=Decimal('120.00'),
            currency='USD',
            payment_method='stripe',
            transaction_id="tx_pay_pend_456",
            status='PENDING',
            paid_at=None
        )

        self.payments_url = reverse('dashboard-payments-list')

    def test_list_payments_unauthenticated_forbidden(self):
        response = self.client.get(self.payments_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_payments_non_admin_forbidden(self):
        coach_token = str(AccessToken.for_user(self.coach_user))
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {coach_token}')
        response = self.client.get(self.payments_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_payments_authenticated_admin_returns_list_and_summary_stats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payments_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        self.assertIn('summary_stats', response.data)
        stats = response.data['summary_stats']
        self.assertEqual(stats['total_count'], 2)
        self.assertEqual(stats['total_amount'], "300.00")
        self.assertEqual(stats['total_platform_fee'], "60.00")
        self.assertEqual(stats['total_net_amount'], "240.00")
        self.assertEqual(stats['succeeded_count'], 1)
        self.assertEqual(stats['succeeded_amount'], "150.00")
        self.assertEqual(stats['succeeded_platform_fee'], "30.00")
        self.assertEqual(stats['pending_count'], 1)
        self.assertEqual(stats['pending_amount'], "150.00")
        self.assertEqual(stats['failed_count'], 0)

        # Check item fields
        item = response.data['results'][0]
        self.assertIn('id', item)
        self.assertIn('user', item)
        self.assertEqual(item['user']['email'], "client_pay@example.com")
        self.assertIn('coach', item)
        self.assertEqual(item['coach']['name'], "Coach Pearl Pay")
        self.assertIn('booking', item)
        self.assertEqual(item['booking']['service_title'], "Relationship Counseling")
        self.assertIn('amount', item)
        self.assertEqual(item['commission_rate'], "20.00")
        self.assertEqual(item['platform_fee'], "30.00")
        self.assertEqual(item['net_amount'], "120.00")
        self.assertIn('status', item)
        self.assertIn('transaction_id', item)

    def test_list_payments_filter_by_status(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payments_url, {'status': 'SUCCEEDED'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], 'SUCCEEDED')
        self.assertEqual(response.data['results'][0]['transaction_id'], 'tx_pay_succ_123')

    def test_list_payments_filter_by_coach_id(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payments_url, {'coach_id': str(self.coach_profile.id)})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_list_payments_filter_by_user_id(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payments_url, {'user_id': str(self.client_user.id)})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_list_payments_search(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payments_url, {'search': 'Counseling'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_list_payments_pagination(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.payments_url, {'page_size': 1})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['count'], 2)
        self.assertIsNotNone(response.data['next'])

    def test_list_payments_date_range_filter(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        today_str = timezone.now().date().isoformat()
        response = self.client.get(self.payments_url, {'start_date': today_str, 'end_date': today_str})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_update_payment_status_unauthenticated_forbidden(self):
        url = reverse('dashboard-payments-status-update', kwargs={'pk': self.payment2.id})
        response = self.client.patch(url, {'status': 'SUCCEEDED'})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_update_payment_status_non_admin_forbidden(self):
        coach_token = str(AccessToken.for_user(self.coach_user))
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {coach_token}')
        url = reverse('dashboard-payments-status-update', kwargs={'pk': self.payment2.id})
        response = self.client.patch(url, {'status': 'SUCCEEDED'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_update_payment_status_success_succeeded(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-payments-status-update', kwargs={'pk': self.payment2.id})
        response = self.client.patch(url, {'status': 'succeeded'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'SUCCEEDED')
        self.assertEqual(response.data['message'], 'Payment status updated successfully.')
        self.assertEqual(response.data['payment']['status'], 'SUCCEEDED')
        self.assertIsNotNone(response.data['payment']['paid_at'])

        # Verify in DB
        self.payment2.refresh_from_db()
        self.assertEqual(self.payment2.status, 'SUCCEEDED')
        self.assertIsNotNone(self.payment2.paid_at)

        # Verify booking status confirmed
        self.booking2.refresh_from_db()
        self.assertEqual(self.booking2.status, 'CONFIRMED')

    def test_update_payment_status_success_failed(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-payments-status-update', kwargs={'pk': self.payment2.id})
        response = self.client.patch(url, {'status': 'FAILED'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'FAILED')

        self.payment2.refresh_from_db()
        self.assertEqual(self.payment2.status, 'FAILED')
        self.booking2.refresh_from_db()
        self.assertEqual(self.booking2.status, 'CANCELLED')

    def test_update_payment_status_invalid_status_bad_request(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-payments-status-update', kwargs={'pk': self.payment2.id})
        response = self.client.patch(url, {'status': 'INVALID_STATUS'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_payment_status_not_found(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        random_uuid = uuid.uuid4()
        url = reverse('dashboard-payments-status-update', kwargs={'pk': random_uuid})
        response = self.client.patch(url, {'status': 'SUCCEEDED'})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class DashboardBiddingManagementTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin_bid@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        self.coach_user1 = User.objects.create_user(
            email="coach1_bid@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        UserProfile.objects.create(user=self.coach_user1, full_name="Coach Alpha")
        self.coach1 = CoachProfile.objects.create(user=self.coach_user1, name="Coach Alpha", verified=True)

        self.coach_user2 = User.objects.create_user(
            email="coach2_bid@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        UserProfile.objects.create(user=self.coach_user2, full_name="Coach Beta")
        self.coach2 = CoachProfile.objects.create(user=self.coach_user2, name="Coach Beta", verified=True)

        self.bidding_url = reverse('dashboard-bidding-list-create')

    def test_create_bidding_session_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        payload = {
            "title": "August Feature Bidding",
            "slot_1_min_price": "100.00",
            "slot_2_min_price": "80.00",
            "slot_3_min_price": "60.00",
            "slot_4_min_price": "40.00",
            "ticket_price": "10.00",
            "bidding_start_date": (now - timedelta(days=1)).isoformat(),
            "bidding_end_date": (now + timedelta(days=3)).isoformat(),
            "featured_start_date": (now + timedelta(days=4)).isoformat(),
            "featured_end_date": (now + timedelta(days=11)).isoformat(),
        }
        response = self.client.post(self.bidding_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], "August Feature Bidding")
        self.assertEqual(len(response.data['slots']), 5)
        self.assertEqual(response.data['slots'][0]['minimum_price'], "100.00")
        self.assertEqual(response.data['slots'][4]['slot_type'], "LOTTERY")

    def test_create_bidding_session_duplicate_active_fails(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        payload = {
            "title": "Session 1",
            "slot_1_min_price": "100.00",
            "slot_2_min_price": "80.00",
            "slot_3_min_price": "60.00",
            "slot_4_min_price": "40.00",
            "ticket_price": "10.00",
            "bidding_start_date": (now - timedelta(days=1)).isoformat(),
            "bidding_end_date": (now + timedelta(days=3)).isoformat(),
            "featured_start_date": (now + timedelta(days=4)).isoformat(),
            "featured_end_date": (now + timedelta(days=11)).isoformat(),
        }
        res1 = self.client.post(self.bidding_url, payload, format='json')
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)

        # Attempt to create another while Session 1 is ACTIVE
        res2 = self.client.post(self.bidding_url, payload, format='json')
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already exists", str(res2.data))

    def test_list_bidding_sessions(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        session = BiddingSession.objects.create(
            title="September Slots",
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=Decimal("150.00"),
            slot_2_min_price=Decimal("120.00"),
            slot_3_min_price=Decimal("100.00"),
            slot_4_min_price=Decimal("80.00"),
            ticket_price=Decimal("15.00"),
            bidding_start_date=now - timedelta(days=1),
            bidding_end_date=now + timedelta(days=2),
            featured_start_date=now + timedelta(days=3),
            featured_end_date=now + timedelta(days=10),
            created_by=self.admin
        )
        for i in range(1, 5):
            BiddingSlot.objects.create(bidding_session=session, slot_number=i, slot_type='BIDDING', minimum_price=Decimal("50.00"))
        BiddingSlot.objects.create(bidding_session=session, slot_number=5, slot_type='LOTTERY', minimum_price=Decimal("15.00"))

        response = self.client.get(self.bidding_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data['results']), 1)

    def test_list_slot_bidders_and_lottery_tickets(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        session = BiddingSession.objects.create(
            title="October Slots",
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=Decimal("150.00"),
            slot_2_min_price=Decimal("120.00"),
            slot_3_min_price=Decimal("100.00"),
            slot_4_min_price=Decimal("80.00"),
            ticket_price=Decimal("15.00"),
            bidding_start_date=now - timedelta(days=1),
            bidding_end_date=now + timedelta(days=2),
            featured_start_date=now + timedelta(days=3),
            featured_end_date=now + timedelta(days=10)
        )
        slot1 = BiddingSlot.objects.create(bidding_session=session, slot_number=1, slot_type='BIDDING', minimum_price=Decimal("150.00"))
        slot5 = BiddingSlot.objects.create(bidding_session=session, slot_number=5, slot_type='LOTTERY', minimum_price=Decimal("15.00"))

        # Place bids on slot 1
        CoachBid.objects.create(bidding_session=session, slot=slot1, coach=self.coach1, amount=Decimal("200.00"))
        CoachBid.objects.create(bidding_session=session, slot=slot1, coach=self.coach2, amount=Decimal("250.00"))

        # Create lottery ticket
        BiddingLotteryTicket.objects.create(
            bidding_session=session,
            coach=self.coach1,
            ticket_number="TKT-OCT-12345",
            purchase_price=Decimal("15.00")
        )

        # Test Slot 1 bidders endpoint
        slot1_bidders_url = reverse('dashboard-bidding-slot-bidders', kwargs={'pk': session.id, 'slot_number': 1})
        resp_bidders = self.client.get(slot1_bidders_url)
        self.assertEqual(resp_bidders.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_bidders.data['bids_count'], 2)
        self.assertEqual(resp_bidders.data['bids'][0]['coach']['name'], "Coach Beta")  # Higher bid first

        # Test Lottery tickets endpoint
        lottery_url = reverse('dashboard-bidding-lottery-tickets', kwargs={'pk': session.id})
        resp_lottery = self.client.get(lottery_url)
        self.assertEqual(resp_lottery.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_lottery.data['total_tickets_sold'], 1)

    def test_finalize_bidding_session(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        session = BiddingSession.objects.create(
            title="Finalize Test Session",
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=Decimal("100.00"),
            slot_2_min_price=Decimal("80.00"),
            slot_3_min_price=Decimal("60.00"),
            slot_4_min_price=Decimal("40.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=now - timedelta(days=2),
            bidding_end_date=now - timedelta(days=1),
            featured_start_date=now,
            featured_end_date=now + timedelta(days=7)
        )
        slot1 = BiddingSlot.objects.create(bidding_session=session, slot_number=1, slot_type='BIDDING', minimum_price=Decimal("100.00"))
        slot2 = BiddingSlot.objects.create(bidding_session=session, slot_number=2, slot_type='BIDDING', minimum_price=Decimal("80.00"))
        slot3 = BiddingSlot.objects.create(bidding_session=session, slot_number=3, slot_type='BIDDING', minimum_price=Decimal("60.00"))
        slot4 = BiddingSlot.objects.create(bidding_session=session, slot_number=4, slot_type='BIDDING', minimum_price=Decimal("40.00"))
        slot5 = BiddingSlot.objects.create(bidding_session=session, slot_number=5, slot_type='LOTTERY', minimum_price=Decimal("10.00"))

        # Bids
        CoachBid.objects.create(bidding_session=session, slot=slot1, coach=self.coach1, amount=Decimal("150.00"))
        CoachBid.objects.create(bidding_session=session, slot=slot1, coach=self.coach2, amount=Decimal("200.00"))
        CoachBid.objects.create(bidding_session=session, slot=slot2, coach=self.coach1, amount=Decimal("90.00"))

        # Lottery ticket for coach 2
        BiddingLotteryTicket.objects.create(
            bidding_session=session,
            coach=self.coach2,
            ticket_number="TKT-FIN-9999",
            purchase_price=Decimal("10.00")
        )

        finalize_url = reverse('dashboard-bidding-finalize', kwargs={'pk': session.id})
        response = self.client.post(finalize_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        session.refresh_from_db()
        self.assertTrue(session.is_finalized)
        self.assertEqual(session.status, BiddingSession.SessionStatus.CLOSED)

        slot1.refresh_from_db()
        self.assertEqual(slot1.winning_coach, self.coach2)
        self.assertEqual(slot1.winning_bid_amount, Decimal("200.00"))

        slot2.refresh_from_db()
        self.assertEqual(slot2.winning_coach, self.coach1)
        self.assertEqual(slot2.winning_bid_amount, Decimal("90.00"))

        slot5.refresh_from_db()
        self.assertEqual(slot5.winning_coach, self.coach2)
        self.assertIsNotNone(slot5.winning_ticket)

    def test_get_current_bidding_session_when_active(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        session = BiddingSession.objects.create(
            title="Active September Bidding",
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=Decimal("100.00"),
            slot_2_min_price=Decimal("80.00"),
            slot_3_min_price=Decimal("60.00"),
            slot_4_min_price=Decimal("40.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=now - timedelta(days=1),
            bidding_end_date=now + timedelta(days=3),
            featured_start_date=now + timedelta(days=4),
            featured_end_date=now + timedelta(days=11)
        )
        BiddingSlot.objects.create(
            bidding_session=session, slot_number=1, slot_type=BiddingSlot.SlotType.BIDDING, minimum_price=Decimal("100.00")
        )
        BiddingSlot.objects.create(
            bidding_session=session, slot_number=5, slot_type=BiddingSlot.SlotType.LOTTERY, minimum_price=Decimal("10.00")
        )

        # Create 2 lottery tickets for slot 5 in this session
        BiddingLotteryTicket.objects.create(
            bidding_session=session,
            coach=self.coach1,
            ticket_number="TICKET-TEST-001",
            purchase_price=Decimal("10.00")
        )
        BiddingLotteryTicket.objects.create(
            bidding_session=session,
            coach=self.coach1,
            ticket_number="TICKET-TEST-002",
            purchase_price=Decimal("10.00")
        )

        current_url = reverse('dashboard-bidding-current')
        response = self.client.get(current_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(session.id))
        self.assertEqual(response.data['title'], "Active September Bidding")
        self.assertEqual(response.data['status'], "ACTIVE")
        self.assertEqual(len(response.data['slots']), 2)
        # Verify slot 1 has 0 bids and slot 5 (lottery) returns the 2 tickets count
        self.assertEqual(response.data['slots'][0]['total_bids_count'], 0)
        self.assertEqual(response.data['slots'][1]['slot_number'], 5)
        self.assertEqual(response.data['slots'][1]['slot_type'], "LOTTERY")
        self.assertEqual(response.data['slots'][1]['total_bids_count'], 2)
        self.assertEqual(response.data['slots'][1]['total_tickets_count'], 2)

    def test_get_current_bidding_session_when_no_active(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        current_url = reverse('dashboard-bidding-current')
        response = self.client.get(current_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data['session'])
        self.assertIn("detail", response.data)

    def test_get_current_bidding_session_unauthorized(self):
        current_url = reverse('dashboard-bidding-current')
        response = self.client.get(current_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_patch_bidding_session_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        session = BiddingSession.objects.create(
            title="Initial Title",
            status=BiddingSession.SessionStatus.DRAFT,
            slot_1_min_price=Decimal("100.00"),
            slot_2_min_price=Decimal("80.00"),
            slot_3_min_price=Decimal("60.00"),
            slot_4_min_price=Decimal("40.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=now + timedelta(days=1),
            bidding_end_date=now + timedelta(days=5),
            featured_start_date=now + timedelta(days=6),
            featured_end_date=now + timedelta(days=13),
            created_by=self.admin
        )
        for i in range(1, 5):
            BiddingSlot.objects.create(bidding_session=session, slot_number=i, slot_type=BiddingSlot.SlotType.BIDDING, minimum_price=Decimal("100.00"))
        slot5 = BiddingSlot.objects.create(bidding_session=session, slot_number=5, slot_type=BiddingSlot.SlotType.LOTTERY, minimum_price=Decimal("10.00"))

        url = reverse('dashboard-bidding-detail', kwargs={'pk': session.id})
        payload = {
            "title": "Updated Title",
            "slot_1_min_price": "150.00",
            "ticket_price": "25.00",
            "status": "ACTIVE"
        }
        response = self.client.patch(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], "Updated Title")
        self.assertEqual(response.data['status'], "ACTIVE")
        self.assertEqual(response.data['slot_1_min_price'], "150.00")
        self.assertEqual(response.data['ticket_price'], "25.00")

        # Verify DB and slots synchronization
        session.refresh_from_db()
        self.assertEqual(session.title, "Updated Title")
        self.assertEqual(session.status, "ACTIVE")
        self.assertEqual(session.slot_1_min_price, Decimal("150.00"))
        self.assertEqual(session.ticket_price, Decimal("25.00"))

        slot1 = session.slots.get(slot_number=1)
        self.assertEqual(slot1.minimum_price, Decimal("150.00"))
        slot5 = session.slots.get(slot_number=5)
        self.assertEqual(slot5.minimum_price, Decimal("25.00"))

    def test_patch_bidding_session_duplicate_active_fails(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        # Create an existing ACTIVE session
        BiddingSession.objects.create(
            title="Active Session",
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=Decimal("100.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=now - timedelta(days=1),
            bidding_end_date=now + timedelta(days=2),
            featured_start_date=now + timedelta(days=3),
            featured_end_date=now + timedelta(days=10)
        )

        draft_session = BiddingSession.objects.create(
            title="Draft Session",
            status=BiddingSession.SessionStatus.DRAFT,
            slot_1_min_price=Decimal("100.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=now + timedelta(days=5),
            bidding_end_date=now + timedelta(days=10),
            featured_start_date=now + timedelta(days=11),
            featured_end_date=now + timedelta(days=18)
        )

        url = reverse('dashboard-bidding-detail', kwargs={'pk': draft_session.id})
        response = self.client.patch(url, {"status": "ACTIVE"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_patch_bidding_session_finalized_fails(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        finalized_session = BiddingSession.objects.create(
            title="Finalized Session",
            status=BiddingSession.SessionStatus.CLOSED,
            is_finalized=True,
            finalized_at=now - timedelta(days=1),
            slot_1_min_price=Decimal("100.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=now - timedelta(days=5),
            bidding_end_date=now - timedelta(days=2),
            featured_start_date=now - timedelta(days=1),
            featured_end_date=now + timedelta(days=6)
        )

        url = reverse('dashboard-bidding-detail', kwargs={'pk': finalized_session.id})
        response = self.client.patch(url, {"title": "New Title"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.data)

    def test_patch_bidding_session_invalid_dates_fails(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        session = BiddingSession.objects.create(
            title="Dates Session",
            status=BiddingSession.SessionStatus.DRAFT,
            slot_1_min_price=Decimal("100.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=now + timedelta(days=1),
            bidding_end_date=now + timedelta(days=5),
            featured_start_date=now + timedelta(days=6),
            featured_end_date=now + timedelta(days=13)
        )

        url = reverse('dashboard-bidding-detail', kwargs={'pk': session.id})
        # Try setting bidding_end_date earlier than bidding_start_date
        response = self.client.patch(url, {
            "bidding_end_date": (now - timedelta(days=1)).isoformat()
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("bidding_end_date", response.data)

    def test_auto_rollover_finalizes_expired_session_and_spawns_next_cycle(self):
        from apps.coaches.models import BiddingAutomationConfig
        from apps.dashboard.services.bidding_management import ensure_bidding_cycle_up_to_date

        now = timezone.now()
        # Configure 24-hour recurring cycle
        BiddingAutomationConfig.objects.create(
            is_enabled=True,
            auto_renew=True,
            title="Daily Featured Bidding",
            cycle_duration_minutes=1440,
            featured_duration_minutes=1440,
            slot_1_min_price=Decimal("100.00"),
            slot_2_min_price=Decimal("80.00"),
            slot_3_min_price=Decimal("60.00"),
            slot_4_min_price=Decimal("40.00"),
            ticket_price=Decimal("10.00"),
            updated_by=self.admin,
        )

        # Create an expired ACTIVE session (ended 5 minutes ago)
        prev_end = now - timedelta(minutes=5)
        expired_session = BiddingSession.objects.create(
            title="Daily Featured Bidding",
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=Decimal("100.00"),
            slot_2_min_price=Decimal("80.00"),
            slot_3_min_price=Decimal("60.00"),
            slot_4_min_price=Decimal("40.00"),
            ticket_price=Decimal("10.00"),
            bidding_start_date=prev_end - timedelta(hours=24),
            bidding_end_date=prev_end,
            featured_start_date=prev_end,
            featured_end_date=prev_end + timedelta(hours=24),
            cycle_duration_minutes=1440,
        )
        slot1 = BiddingSlot.objects.create(bidding_session=expired_session, slot_number=1, slot_type='BIDDING', minimum_price=Decimal("100.00"))
        for i in range(2, 5):
            BiddingSlot.objects.create(bidding_session=expired_session, slot_number=i, slot_type='BIDDING', minimum_price=Decimal("40.00"))
        BiddingSlot.objects.create(bidding_session=expired_session, slot_number=5, slot_type='LOTTERY', minimum_price=Decimal("10.00"))

        CoachBid.objects.create(bidding_session=expired_session, slot=slot1, coach=self.coach1, amount=Decimal("175.00"))

        # Coach hits active bidding endpoint -> should auto-finalize expired session and open next cycle
        coach_token = str(AccessToken.for_user(self.coach_user1))
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {coach_token}')
        resp = self.client.get(reverse('coach-active-bidding'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data['is_open_for_bidding'])
        self.assertNotEqual(resp.data['id'], str(expired_session.id))
        self.assertEqual(len(resp.data['slots']), 5)

        # Verify expired session was finalized with winner
        expired_session.refresh_from_db()
        self.assertTrue(expired_session.is_finalized)
        self.assertEqual(expired_session.status, BiddingSession.SessionStatus.CLOSED)
        slot1.refresh_from_db()
        self.assertEqual(slot1.winning_coach, self.coach1)
        self.assertEqual(slot1.winning_bid_amount, Decimal("175.00"))

        # Verify new active session inherited schedule & prices
        new_session = BiddingSession.objects.get(id=resp.data['id'])
        self.assertTrue(new_session.auto_generated)
        self.assertEqual(new_session.bidding_start_date, prev_end)
        self.assertEqual(new_session.bidding_end_date, prev_end + timedelta(hours=24))
        self.assertEqual(new_session.slot_1_min_price, Decimal("100.00"))

        # Fast-path cache gate: subsequent check runs 0 SQL queries
        with self.assertNumQueries(0):
            self.assertFalse(ensure_bidding_cycle_up_to_date())

    def test_auto_rollover_downtime_catchup_skips_empty_past_cycles(self):
        from apps.coaches.models import BiddingAutomationConfig
        from apps.dashboard.services.bidding_management import ensure_bidding_cycle_up_to_date

        now = timezone.now()
        BiddingAutomationConfig.objects.create(
            is_enabled=True,
            auto_renew=True,
            title="Daily Catchup Bidding",
            cycle_duration_minutes=1440,
            featured_duration_minutes=1440,
            slot_1_min_price=Decimal("50.00"),
            ticket_price=Decimal("5.00"),
        )
        # Ended 3 days and 2 hours ago
        prev_end = now - timedelta(days=3, hours=2)
        expired_session = BiddingSession.objects.create(
            title="Old Session",
            status=BiddingSession.SessionStatus.ACTIVE,
            bidding_start_date=prev_end - timedelta(days=1),
            bidding_end_date=prev_end,
            featured_start_date=prev_end,
            featured_end_date=prev_end + timedelta(days=1),
            cycle_duration_minutes=1440,
        )

        self.assertTrue(ensure_bidding_cycle_up_to_date(force_check=True))
        expired_session.refresh_from_db()
        self.assertTrue(expired_session.is_finalized)

        # Only ONE new active session should exist covering `now`
        active_qs = BiddingSession.objects.filter(status=BiddingSession.SessionStatus.ACTIVE)
        self.assertEqual(active_qs.count(), 1)
        new_active = active_qs.first()
        self.assertLessEqual(new_active.bidding_start_date, now)
        self.assertGreater(new_active.bidding_end_date, now)

    def test_automation_endpoints_and_online_offline_toggle(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        automation_url = reverse('dashboard-bidding-automation')
        toggle_url = reverse('dashboard-bidding-toggle')

        # 1. Configure weekly automation & bring online
        patch_resp = self.client.patch(automation_url, {
            "is_enabled": True,
            "auto_renew": True,
            "cycle_duration_minutes": 10080,
            "featured_duration_minutes": 10080,
            "slot_1_min_price": "200.00",
            "ticket_price": "20.00",
        }, format='json')
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(patch_resp.data['is_enabled'])
        self.assertTrue(patch_resp.data['auto_renew'])
        self.assertTrue(patch_resp.data['has_active_session'])
        self.assertEqual(patch_resp.data['cycle_duration_minutes'], 10080)

        # 2. Turn bidding offline -> active session closes, coach sees no active session
        off_resp = self.client.post(toggle_url, {"is_enabled": False}, format='json')
        self.assertEqual(off_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(off_resp.data['automation']['is_enabled'])
        self.assertFalse(off_resp.data['automation']['has_active_session'])
        self.assertEqual(BiddingSession.objects.filter(status=BiddingSession.SessionStatus.ACTIVE).count(), 0)

        coach_token = str(AccessToken.for_user(self.coach_user1))
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {coach_token}')
        coach_resp = self.client.get(reverse('coach-active-bidding'))
        self.assertEqual(coach_resp.status_code, status.HTTP_200_OK)
        self.assertIsNone(coach_resp.data['session'])

        # 3. Turn bidding back online -> immediately starts a new session with saved config
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        on_resp = self.client.post(toggle_url, {"is_enabled": True}, format='json')
        self.assertEqual(on_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(on_resp.data['automation']['is_enabled'])
        self.assertTrue(on_resp.data['automation']['has_active_session'])
        self.assertIsNotNone(on_resp.data['session'])
        self.assertEqual(on_resp.data['session']['slot_1_min_price'], "200.00")

    def test_process_bidding_cycles_management_command(self):
        from io import StringIO
        from django.core.management import call_command
        from apps.coaches.models import BiddingAutomationConfig

        now = timezone.now()
        BiddingAutomationConfig.objects.create(
            is_enabled=True,
            auto_renew=True,
            cycle_duration_minutes=60,
            featured_duration_minutes=60,
            slot_1_min_price=Decimal("75.00"),
            ticket_price=Decimal("10.00"),
        )
        expired = BiddingSession.objects.create(
            title="Cron Rollover Test",
            status=BiddingSession.SessionStatus.ACTIVE,
            bidding_start_date=now - timedelta(hours=2),
            bidding_end_date=now - timedelta(minutes=10),
            featured_start_date=now - timedelta(minutes=10),
            featured_end_date=now + timedelta(minutes=50),
        )

        out = StringIO()
        call_command('process_bidding_cycles', stdout=out)
        self.assertIn("rolled over", out.getvalue().lower())

        expired.refresh_from_db()
        self.assertTrue(expired.is_finalized)
        self.assertEqual(BiddingSession.objects.filter(status=BiddingSession.SessionStatus.ACTIVE).count(), 1)



class DashboardOverviewAPITests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin.overview@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        self.regular_user = User.objects.create_user(
            email="user.overview@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.user_token = str(AccessToken.for_user(self.regular_user))

        self.coach_user = User.objects.create_user(
            email="coach.overview@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_token = str(AccessToken.for_user(self.coach_user))

        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Amanda",
            status=CoachProfile.CoachStatus.APPROVED,
            specialties=["Relationship Recovery"],
            years_of_experience=8
        )

        self.overview_url = reverse('dashboard-overview')

    def test_dashboard_overview_unauthenticated_forbidden(self):
        response = self.client.get(self.overview_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_dashboard_overview_regular_user_forbidden(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.user_token}')
        response = self.client.get(self.overview_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_dashboard_overview_coach_forbidden(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.coach_token}')
        response = self.client.get(self.overview_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_dashboard_overview_admin_success_structure(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.overview_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.data
        self.assertIn('summary_cards', data)
        self.assertIn('recent_activity', data)
        self.assertIn('featured_coaches_bidding', data)
        self.assertIn('coach_approval', data)
        self.assertIn('revenue_overview', data)

        # Verify summary cards keys
        summary_cards = data['summary_cards']
        expected_cards_keys = [
            'total_users', 'active_coaches', 'total_revenue', 'new_signups_today',
            'bookings_today', 'instant_texts', 'instant_calls', 'pending_reports'
        ]
        for k in expected_cards_keys:
            self.assertIn(k, summary_cards)

        # Verify recent activity (empty fallback when no activities)
        self.assertIsInstance(data['recent_activity'], list)
        self.assertEqual(len(data['recent_activity']), 0)

        # Verify featured coaches bidding (empty fallback when no active session)
        self.assertIsInstance(data['featured_coaches_bidding'], list)
        self.assertEqual(len(data['featured_coaches_bidding']), 0)

        # Verify coach approval (empty fallback when no pending coaches)
        self.assertIn('total_pending_count', data['coach_approval'])
        self.assertEqual(data['coach_approval']['total_pending_count'], 0)
        self.assertEqual(data['coach_approval']['coaches'], [])

        # Verify revenue overview (empty fallback when no revenue records)
        revenue_overview = data['revenue_overview']
        self.assertIn('chart_data', revenue_overview)
        self.assertEqual(revenue_overview['chart_data'], [])
        self.assertIn('this_month', revenue_overview)
        this_month = revenue_overview['this_month']
        self.assertEqual(this_month['monthly_revenue'], 0.0)
        self.assertEqual(this_month['platform_fees'], 0.0)
        self.assertEqual(this_month['net_earnings'], 0.0)

    def test_dashboard_overview_metrics_accuracy(self):
        # Create pending coach
        pending_user = User.objects.create_user(
            email="pending.coach@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        CoachProfile.objects.create(
            user=pending_user,
            name="Robert McFall",
            status=CoachProfile.CoachStatus.PENDING,
            specialties=["Relationship Recovery"],
            years_of_experience=8
        )

        # Create report
        Report.objects.create(
            reporter=self.regular_user,
            reported_user=self.coach_user,
            reason="Inappropriate behavior",
            status="PENDING"
        )

        # Create conversation & messages
        conv = Conversation.objects.create(type="DIRECT")
        ConversationMessage.objects.create(
            conversation=conv,
            sender=self.regular_user,
            message="Hello Coach",
            message_type="TEXT"
        )

        # Create Call
        Call.objects.create(
            conversation=conv,
            caller=self.regular_user,
            receiver=self.coach_user,
            type="AUDIO",
            status="COMPLETED",
            started_at=timezone.now()
        )

        # Create Booking
        schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Intro Call",
            start_time=timezone.now(),
            end_time=timezone.now() + timezone.timedelta(minutes=30)
        )
        service = Service.objects.create(
            coach=self.coach_profile,
            title="1-on-1 Consultation",
            duration=30,
            price=Decimal("100.00")
        )
        booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.regular_user,
            service=service,
            schedule=schedule,
            status="CONFIRMED"
        )

        # Create Payment
        ServicePayment.objects.create(
            booking=booking,
            user=self.regular_user,
            coach=self.coach_profile,
            amount=Decimal("100.00"),
            transaction_id="tx_overview_123",
            status=ServicePayment.ServicePaymentChoice.SUCCEEDED,
            paid_at=timezone.now()
        )

        # Create active bidding session
        now = timezone.now()
        b_session = BiddingSession.objects.create(
            title="Active Slots",
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=Decimal("100.00"),
            slot_2_min_price=Decimal("80.00"),
            slot_3_min_price=Decimal("60.00"),
            slot_4_min_price=Decimal("40.00"),
            ticket_price=Decimal("20.00"),
            bidding_start_date=now - timezone.timedelta(days=1),
            bidding_end_date=now + timezone.timedelta(days=2),
            featured_start_date=now + timezone.timedelta(days=3),
            featured_end_date=now + timezone.timedelta(days=10),
            created_by=self.admin
        )
        for i in range(1, 5):
            BiddingSlot.objects.create(
                bidding_session=b_session,
                slot_number=i,
                slot_type='BIDDING',
                minimum_price=Decimal("50.00")
            )
        BiddingSlot.objects.create(
            bidding_session=b_session,
            slot_number=5,
            slot_type='LOTTERY',
            minimum_price=Decimal("20.00")
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.overview_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        cards = response.data['summary_cards']
        self.assertEqual(cards['total_users'], 1)  # self.regular_user
        self.assertEqual(cards['active_coaches'], 1)  # self.coach_profile
        self.assertGreaterEqual(cards['total_revenue'], 100.0)
        self.assertGreaterEqual(cards['bookings_today'], 1)
        self.assertGreaterEqual(cards['instant_texts'], 1)
        self.assertGreaterEqual(cards['instant_calls'], 1)
        self.assertGreaterEqual(cards['pending_reports'], 1)

        # Pending coaches
        coach_approval = response.data['coach_approval']
        self.assertGreaterEqual(coach_approval['total_pending_count'], 1)
        pending_names = [c['name'] for c in coach_approval['coaches']]
        self.assertIn("Robert McFall", pending_names)

        # Recent activities exist
        self.assertGreaterEqual(len(response.data['recent_activity']), 1)

        # Featured coaches bidding slots exist
        self.assertEqual(len(response.data['featured_coaches_bidding']), 5)

        # Revenue overview has chart data and positive monthly revenue
        rev_overview = response.data['revenue_overview']
        self.assertEqual(len(rev_overview['chart_data']), 8)
        self.assertGreaterEqual(rev_overview['this_month']['monthly_revenue'], 100.0)


class DashboardFinancialStatsTests(APITestCase):
    def setUp(self):
        # Admin user
        self.admin = User.objects.create_user(
            email="admin_fin_stats@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        # Regular user
        self.regular_user = User.objects.create_user(
            email="user_fin_stats@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.regular_token = str(AccessToken.for_user(self.regular_user))

        # Coach user & profile
        self.coach_user = User.objects.create_user(
            email="coach_fin_stats@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Fin Stats"
        )

        # Service & Schedule
        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Mindset Coaching",
            duration=45,
            price=100.00,
            is_active=True
        )
        self.schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Afternoon Slot",
            start_time=timezone.now(),
            end_time=timezone.now() + timedelta(minutes=45)
        )
        self.booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.regular_user,
            service=self.service,
            schedule=self.schedule,
            status='CONFIRMED'
        )

        self.financial_stats_url = reverse('dashboard-financial-stats')

    def test_financial_stats_requires_authentication(self):
        response = self.client.get(self.financial_stats_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_financial_stats_forbidden_for_non_admin(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.regular_token}')
        response = self.client.get(self.financial_stats_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_financial_stats_empty_database(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.financial_stats_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_payment_today'], '0.00')
        self.assertEqual(response.data['platform_earnings_today'], '0.00')
        self.assertEqual(response.data['total_pending_payouts_amount'], '0.00')
        self.assertEqual(response.data['open_disputes_count'], 0)

    def test_financial_stats_aggregated_data(self):
        now = timezone.now()
        yesterday = now - timedelta(days=1)

        # 1. Succeeded payment today (counted)
        ServicePayment.objects.create(
            booking=self.booking,
            user=self.regular_user,
            coach=self.coach_profile,
            amount=Decimal('200.00'),
            commission_rate=Decimal('20.00'),
            platform_fee=Decimal('40.00'),
            net_amount=Decimal('160.00'),
            payment_method='stripe',
            transaction_id='tx_today_1',
            status=ServicePayment.ServicePaymentChoice.SUCCEEDED,
            paid_at=now
        )

        # 2. Succeeded payment today with null paid_at but created_at today (counted)
        ServicePayment.objects.create(
            booking=self.booking,
            user=self.regular_user,
            coach=self.coach_profile,
            amount=Decimal('50.00'),
            commission_rate=Decimal('10.00'),
            platform_fee=Decimal('5.00'),
            net_amount=Decimal('45.00'),
            payment_method='stripe',
            transaction_id='tx_today_2',
            status=ServicePayment.ServicePaymentChoice.SUCCEEDED,
            paid_at=None
        )

        # 3. Failed payment today (NOT counted)
        ServicePayment.objects.create(
            booking=self.booking,
            user=self.regular_user,
            coach=self.coach_profile,
            amount=Decimal('300.00'),
            commission_rate=Decimal('20.00'),
            platform_fee=Decimal('60.00'),
            net_amount=Decimal('240.00'),
            payment_method='stripe',
            transaction_id='tx_failed_today',
            status=ServicePayment.ServicePaymentChoice.FAILED,
            paid_at=now
        )

        # 4. Succeeded payment yesterday (NOT counted in today's stats)
        yesterday_payment = ServicePayment.objects.create(
            booking=self.booking,
            user=self.regular_user,
            coach=self.coach_profile,
            amount=Decimal('150.00'),
            commission_rate=Decimal('20.00'),
            platform_fee=Decimal('30.00'),
            net_amount=Decimal('120.00'),
            payment_method='stripe',
            transaction_id='tx_yesterday',
            status=ServicePayment.ServicePaymentChoice.SUCCEEDED,
            paid_at=yesterday
        )
        ServicePayment.objects.filter(id=yesterday_payment.id).update(created_at=yesterday)

        # 5. Pending payout request (counted in total_pending_payouts_amount)
        PayoutRequest.objects.create(
            coach=self.coach_profile,
            amount=Decimal('125.50'),
            status=PayoutRequest.PayoutStatus.PENDING
        )

        # 6. Approved payout request (NOT counted in pending payouts)
        PayoutRequest.objects.create(
            coach=self.coach_profile,
            amount=Decimal('75.00'),
            status=PayoutRequest.PayoutStatus.APPROVED
        )

        # 7. Rejected payout request (NOT counted in pending payouts)
        PayoutRequest.objects.create(
            coach=self.coach_profile,
            amount=Decimal('50.00'),
            status=PayoutRequest.PayoutStatus.REJECTED
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.financial_stats_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Expected today payments: 200.00 + 50.00 = 250.00
        self.assertEqual(response.data['total_payment_today'], '250.00')
        # Expected today platform fee: 40.00 + 5.00 = 45.00
        self.assertEqual(response.data['platform_earnings_today'], '45.00')
        # Expected pending payouts: 125.50
        self.assertEqual(response.data['total_pending_payouts_amount'], '125.50')
        # Expected open disputes: 0 (dummy data with TODO)
        self.assertEqual(response.data['open_disputes_count'], 0)

    def test_alternate_endpoints(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        urls = [
            reverse('dashboard-financial-stats'),
            reverse('dashboard-payments-stats'),
            reverse('finance-financial-stats'),
            reverse('finance-stats'),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertIn('total_payment_today', response.data)
            self.assertIn('platform_earnings_today', response.data)
            self.assertIn('total_pending_payouts_amount', response.data)
            self.assertIn('open_disputes_count', response.data)

    def test_direct_service_call(self):
        from apps.dashboard.services.payment_management import get_financial_stats
        stats = get_financial_stats()
        self.assertIn('total_payment_today', stats)
        self.assertIn('platform_earnings_today', stats)
        self.assertIn('total_pending_payouts_amount', stats)
        self.assertEqual(stats['open_disputes_count'], 0)


class DashboardFinancialChartTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin_chart@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        self.regular_user = User.objects.create_user(
            email="user_chart@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.regular_token = str(AccessToken.for_user(self.regular_user))

        self.coach_user = User.objects.create_user(
            email="coach_chart@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Chart"
        )

        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Chart Session",
            duration=30,
            price=80.00,
            is_active=True
        )
        self.schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Chart Slot",
            start_time=timezone.now(),
            end_time=timezone.now() + timedelta(minutes=30)
        )
        self.booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.regular_user,
            service=self.service,
            schedule=self.schedule,
            status='COMPLETED'
        )

        self.plan = Plan.objects.create(
            name="Chart Plan",
            price=Decimal('40.00'),
            currency="USD",
            type=Plan.PlanType.USER,
            duration_days=30,
            features=[],
            is_active=True,
            billing_cycle=Plan.BillingCycle.MONTHLY
        )

        self.chart_url = reverse('dashboard-financial-chart')

    def _add_subscription(self, transaction_id, created_at, status_value=Subscription.SubscriptionStatus.ACTIVE):
        subscription = Subscription.objects.create(
            user=self.regular_user,
            plan=self.plan,
            status=status_value,
            transaction_id=transaction_id,
            starts_at=created_at,
            ends_at=created_at + timedelta(days=30),
            auto_renew=True
        )
        Subscription.objects.filter(id=subscription.id).update(created_at=created_at)
        return subscription

    def _add_session_payment(self, transaction_id, amount, paid_at, status_value=ServicePayment.ServicePaymentChoice.SUCCEEDED):
        payment = ServicePayment.objects.create(
            booking=self.booking,
            user=self.regular_user,
            coach=self.coach_profile,
            amount=Decimal(amount),
            commission_rate=Decimal('20.00'),
            platform_fee=Decimal('0.00'),
            net_amount=Decimal(amount),
            payment_method='stripe',
            transaction_id=transaction_id,
            status=status_value,
            paid_at=paid_at
        )
        return payment

    def test_financial_chart_requires_authentication(self):
        response = self.client.get(self.chart_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_financial_chart_forbidden_for_non_admin(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.regular_token}')
        response = self.client.get(self.chart_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_financial_chart_defaults_to_last_6_months(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.chart_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.data
        now = timezone.now()
        self.assertEqual(len(data['data']), 6)
        self.assertEqual(data['end_month'], now.month)
        self.assertEqual(data['end_year'], now.year)
        self.assertEqual(data['summary']['month_count'], 6)

        for field in ('subscription', 'pay_per_minute', 'credit', 'session'):
            self.assertIn(field, data['series'])
            self.assertEqual(len(data['series'][field]), 6)
            self.assertIn(field, data['summary'])
            self.assertIn('total', data['summary'][field])
            self.assertIn('average', data['summary'][field])
            self.assertIn('peak', data['summary'][field])

    def test_financial_chart_returns_all_four_fields_per_month(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.chart_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        for row in response.data['data']:
            for field in ('subscription', 'pay_per_minute', 'credit', 'session'):
                self.assertIn(field, row)
                self.assertIn(f"{field}_display", row)
            self.assertIn('total', row)
            self.assertIn('iso_month', row)
            self.assertIn('month_name', row)

    def test_financial_chart_placeholder_fields_flagged(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.chart_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # TODO: pay_per_minute and credit are placeholders until their ledgers exist.
        self.assertTrue(response.data['summary']['is_placeholder'])
        self.assertEqual(response.data['summary']['placeholder_fields'], ['pay_per_minute', 'credit'])
        for row in response.data['data']:
            self.assertEqual(row['pay_per_minute'], 0.0)
            self.assertEqual(row['credit'], 0.0)

    def test_financial_chart_aggregates_real_data(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()

        self._add_subscription('chart_sub_now', now)
        self._add_session_payment('chart_pay_now', '100.00', now)

        response = self.client.get(self.chart_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        current_row = response.data['data'][-1]
        self.assertEqual(current_row['iso_month'], f"{now.year}-{now.month:02d}")
        self.assertEqual(current_row['subscription'], 40.0)
        self.assertEqual(current_row['session'], 100.0)
        self.assertEqual(current_row['total'], 140.0)
        self.assertEqual(response.data['summary']['subscription']['total'], 40.0)
        self.assertEqual(response.data['summary']['session']['total'], 100.0)
        self.assertEqual(response.data['summary']['grand_total'], 140.0)

    def test_financial_chart_ignores_non_active_and_failed_records(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()

        self._add_subscription('chart_sub_pending', now, status_value=Subscription.SubscriptionStatus.PENDING)
        self._add_session_payment('chart_pay_failed', '75.00', now, status_value=ServicePayment.ServicePaymentChoice.FAILED)

        response = self.client.get(self.chart_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        current_row = response.data['data'][-1]
        self.assertEqual(current_row['subscription'], 0.0)
        self.assertEqual(current_row['session'], 0.0)

    def test_financial_chart_custom_range(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.chart_url, {
            'start_month': 1, 'start_year': 2025,
            'end_month': 3, 'end_year': 2025
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.data
        self.assertEqual(len(data['data']), 3)
        self.assertEqual(data['start_month'], 1)
        self.assertEqual(data['start_year'], 2025)
        self.assertEqual(data['end_month'], 3)
        self.assertEqual(data['end_year'], 2025)
        self.assertEqual(
            [row['iso_month'] for row in data['data']],
            ['2025-01', '2025-02', '2025-03']
        )

    def test_financial_chart_aggregates_previous_month_data(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        now = timezone.now()
        previous_month_dt = now.replace(day=1) - timedelta(days=1)

        self._add_subscription('chart_sub_prev', previous_month_dt)
        self._add_session_payment('chart_pay_prev', '55.50', previous_month_dt)

        response = self.client.get(self.chart_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        previous_row = response.data['data'][-2]
        self.assertEqual(
            previous_row['iso_month'],
            f"{previous_month_dt.year}-{previous_month_dt.month:02d}"
        )
        self.assertEqual(previous_row['subscription'], 40.0)
        self.assertEqual(previous_row['session'], 55.5)

    def test_financial_chart_validation_errors(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        # start month out of range
        response = self.client.get(self.chart_url, {'start_month': 13})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('start_month', response.data)

        # end month out of range
        response = self.client.get(self.chart_url, {'end_month': 0})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('end_month', response.data)

        # start after end
        response = self.client.get(self.chart_url, {
            'start_month': 6, 'start_year': 2025,
            'end_month': 1, 'end_year': 2025
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('detail', response.data)

    def test_financial_chart_direct_service_call(self):
        from apps.dashboard.services.financial_charts import get_financial_chart_data
        data = get_financial_chart_data()
        self.assertEqual(len(data['data']), 6)
        self.assertIn('summary', data)
        self.assertEqual(data['summary']['currency'], 'USD')


from django.core.files.uploadedfile import SimpleUploadedFile
from django.core import mail
from apps.main.models import Notification, NotificationAttachment

class DashboardSendMessageTests(APITestCase):
    def setUp(self):
        # Admin user
        self.admin = User.objects.create_user(
            email="admin_msg@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        # Regular user
        self.user = User.objects.create_user(
            email="client_msg@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.user_profile, _ = UserProfile.objects.get_or_create(user=self.user)
        self.user_profile.full_name = "Alice Client"
        self.user_profile.save()
        self.user_token = str(AccessToken.for_user(self.user))

        # Coach user & profile
        self.coach_user = User.objects.create_user(
            email="coach_msg@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Bob",
            status=CoachProfile.CoachStatus.APPROVED
        )

        self.send_message_url = reverse('dashboard-send-message')
        self.messages_send_alias_url = reverse('dashboard-messages-send')

    def test_send_message_to_user_success_without_attachment(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        mail.outbox = []

        payload = {
            "user_type": "user",
            "id": str(self.user.id),
            "message_title": "Account Notification",
            "message_body": "Hello Alice, this is an update regarding your profile."
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['recipient_email'], self.user.email)
        self.assertEqual(response.data['recipient_name'], "Alice Client")
        self.assertEqual(response.data['user_type'], "user")
        self.assertEqual(response.data['message_title'], "Account Notification")
        self.assertFalse(response.data['has_attachment'])

        # Check outbox
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "Account Notification")
        self.assertIn("Hello Alice", mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].to, [self.user.email])

        # Check database notification entry
        notif = Notification.objects.filter(user=self.user, type='ADMIN_MESSAGE').first()
        self.assertIsNotNone(notif)
        self.assertEqual(notif.title, "Account Notification")
        self.assertEqual(notif.created_by, self.admin)

    def test_send_message_to_user_success_with_attachment(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        mail.outbox = []

        file = SimpleUploadedFile("guide.pdf", b"%PDF-1.4 dummy pdf content", content_type="application/pdf")

        payload = {
            "user_type": "user",
            "id": str(self.user.id),
            "message_title": "Important Document",
            "message_body": "Please review the attached guide.",
            "attachment": file
        }

        response = self.client.post(self.send_message_url, payload, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['has_attachment'])

        # Check email attachment
        self.assertEqual(len(mail.outbox), 1)
        sent_email = mail.outbox[0]
        self.assertEqual(len(sent_email.attachments), 1)
        self.assertEqual(sent_email.attachments[0][0], "guide.pdf")

        # Check in-app notification attachment
        notif = Notification.objects.filter(user=self.user, title="Important Document").first()
        self.assertIsNotNone(notif)
        self.assertTrue(NotificationAttachment.objects.filter(notification=notif).exists())

    def test_send_message_to_coach_success_using_coach_profile_id(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        mail.outbox = []

        payload = {
            "user_type": "coach",
            "id": str(self.coach_profile.id),
            "message_title": "Coach Onboarding Update",
            "message_body": "Welcome Coach Bob to the platform!"
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['recipient_email'], self.coach_user.email)
        self.assertEqual(response.data['recipient_name'], "Coach Bob")
        self.assertEqual(response.data['user_type'], "coach")

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.coach_user.email])

    def test_send_message_to_coach_success_using_user_id(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        mail.outbox = []

        payload = {
            "user_type": "coach",
            "id": str(self.coach_user.id),
            "message_title": "Schedule Reminder",
            "message_body": "Please update your calendar slots."
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['recipient_email'], self.coach_user.email)
        self.assertEqual(len(mail.outbox), 1)

    def test_send_message_field_aliases_and_case_insensitivity(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        mail.outbox = []

        payload = {
            "user_type": "USER",
            "user_id": str(self.user.id),
            "title": "Alias Title",
            "body": "Alias Body Content"
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['user_type'], "user")
        self.assertEqual(response.data['message_title'], "Alias Title")
        self.assertEqual(len(mail.outbox), 1)

    def test_send_message_messages_send_alias_route(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        mail.outbox = []

        payload = {
            "user_type": "user",
            "id": str(self.user.id),
            "message_title": "Route Alias Test",
            "message_body": "Testing /messages/send/ alias"
        }

        response = self.client.post(self.messages_send_alias_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)

    def test_send_message_invalid_user_type(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        payload = {
            "user_type": "admin",
            "id": str(self.user.id),
            "message_title": "Invalid Type",
            "message_body": "Testing invalid type"
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('user_type', response.data)

    def test_send_message_user_not_found(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        payload = {
            "user_type": "user",
            "id": str(uuid.uuid4()),
            "message_title": "Ghost User",
            "message_body": "This user does not exist."
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_send_message_coach_not_found(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        payload = {
            "user_type": "coach",
            "id": str(uuid.uuid4()),
            "message_title": "Ghost Coach",
            "message_body": "This coach does not exist."
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_send_message_missing_required_fields(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')

        payload = {
            "user_type": "user",
            "id": str(self.user.id)
            # missing message_title and message_body
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('message_title', response.data)
        self.assertIn('message_body', response.data)

    def test_send_message_unauthorized_regular_user(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.user_token}')

        payload = {
            "user_type": "user",
            "id": str(self.user.id),
            "message_title": "Unauthorized Test",
            "message_body": "Regular user trying to send admin message"
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_send_message_unauthenticated(self):
        payload = {
            "user_type": "user",
            "id": str(self.user.id),
            "message_title": "Unauthenticated Test",
            "message_body": "No auth token"
        }

        response = self.client.post(self.send_message_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


from apps.main.models import AdminNotification

class DashboardAdminNotificationTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin_notif@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.admin_token = str(AccessToken.for_user(self.admin))

        self.other_admin = User.objects.create_user(
            email="other_admin@example.com",
            password="Password@123",
            role=User.Roles.ADMIN,
            is_staff=True
        )

        self.regular_user = User.objects.create_user(
            email="user_notif@example.com",
            password="Password@123",
            role=User.Roles.USER
        )
        self.user_token = str(AccessToken.for_user(self.regular_user))

        # Create sample notifications
        self.notif1 = AdminNotification.objects.create(
            title="New Coach Registered",
            message="Coach Alice has registered and submitted credentials.",
            notification_type=AdminNotification.NotificationType.COACH_APPLICATION,
            target_id="coach-uuid-123",
            metadata={"specialty": "Fitness"},
            is_read=False
        )
        self.notif2 = AdminNotification.objects.create(
            title="Payout Request Pending",
            message="Coach Bob requested a payout of $250.00.",
            notification_type=AdminNotification.NotificationType.PAYOUT_REQUEST,
            target_id="payout-uuid-456",
            metadata={"amount": 250.0},
            is_read=False
        )
        self.notif3 = AdminNotification.objects.create(
            title="System Maintenance Complete",
            message="Routine maintenance completed successfully.",
            notification_type=AdminNotification.NotificationType.SYSTEM,
            is_read=True,
            read_at=timezone.now()
        )
        # Targeted to other admin specifically (should not appear for self.admin)
        self.notif_other = AdminNotification.objects.create(
            recipient=self.other_admin,
            title="Private Alert for Other Admin",
            message="Only other admin should see this.",
            notification_type=AdminNotification.NotificationType.SYSTEM,
            is_read=False
        )

        self.list_url = reverse('dashboard-admin-notifications-list')
        self.bulk_read_url = reverse('dashboard-admin-notifications-bulk-mark-read')
        self.bulk_delete_url = reverse('dashboard-admin-notifications-bulk-delete')

    def test_list_notifications_admin_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('results', response.data)
        self.assertIn('total_count', response.data)
        self.assertIn('unread_count', response.data)
        self.assertIn('read_count', response.data)

        # 3 notifications accessible (broadcast ones), other_admin's private notif excluded
        self.assertEqual(response.data['total_count'], 3)
        self.assertEqual(response.data['unread_count'], 2)
        self.assertEqual(response.data['read_count'], 1)
        self.assertEqual(len(response.data['results']), 3)

    def test_list_notifications_search_filter(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(f"{self.list_url}?search=Alice")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['title'], "New Coach Registered")

    def test_list_notifications_filter_is_read(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        # Filter unread
        res_unread = self.client.get(f"{self.list_url}?is_read=false")
        self.assertEqual(res_unread.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_unread.data['results']), 2)

        # Filter read
        res_read = self.client.get(f"{self.list_url}?is_read=true")
        self.assertEqual(res_read.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_read.data['results']), 1)
        self.assertEqual(res_read.data['results'][0]['title'], "System Maintenance Complete")

    def test_list_notifications_filter_type(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        response = self.client.get(f"{self.list_url}?type=COACH_APPLICATION")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['notification_type'], "COACH_APPLICATION")

    def test_retrieve_single_notification_detail(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-admin-notifications-detail', kwargs={'pk': str(self.notif1.id)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(self.notif1.id))
        self.assertEqual(response.data['title'], "New Coach Registered")
        self.assertEqual(response.data['target_id'], "coach-uuid-123")
        self.assertEqual(response.data['metadata'], {"specialty": "Fitness"})

    def test_mark_single_notification_as_read(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-admin-notifications-mark-read', kwargs={'pk': str(self.notif1.id)})
        response = self.client.patch(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_read'])
        self.assertIsNotNone(response.data['read_at'])

        self.notif1.refresh_from_db()
        self.assertTrue(self.notif1.is_read)
        self.assertIsNotNone(self.notif1.read_at)

    def test_bulk_mark_notifications_as_read_by_ids(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        payload = {
            "notification_ids": [str(self.notif1.id), str(self.notif2.id)]
        }
        response = self.client.post(self.bulk_read_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['updated_count'], 2)
        self.assertEqual(response.data['unread_count'], 0)

        self.notif1.refresh_from_db()
        self.notif2.refresh_from_db()
        self.assertTrue(self.notif1.is_read)
        self.assertTrue(self.notif2.is_read)

    def test_bulk_mark_all_notifications_as_read(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        payload = {"mark_all": True}
        response = self.client.post(self.bulk_read_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['updated_count'], 2)
        self.assertEqual(response.data['unread_count'], 0)

    def test_bulk_mark_read_invalid_payload(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        payload = {"notification_ids": []}
        response = self.client.post(self.bulk_read_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_single_notification(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        url = reverse('dashboard-admin-notifications-detail', kwargs={'pk': str(self.notif1.id)})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(AdminNotification.objects.filter(id=self.notif1.id).exists())

    def test_delete_bulk_notifications(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        payload = {
            "notification_ids": [str(self.notif1.id), str(self.notif2.id)]
        }
        response = self.client.post(self.bulk_delete_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['deleted_count'], 2)
        self.assertFalse(AdminNotification.objects.filter(id__in=[self.notif1.id, self.notif2.id]).exists())

    def test_permissions_regular_user_forbidden(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.user_token}')
        # List
        res_list = self.client.get(self.list_url)
        self.assertEqual(res_list.status_code, status.HTTP_403_FORBIDDEN)
        # Mark read
        url = reverse('dashboard-admin-notifications-mark-read', kwargs={'pk': str(self.notif1.id)})
        res_read = self.client.patch(url)
        self.assertEqual(res_read.status_code, status.HTTP_403_FORBIDDEN)
        # Delete
        url_del = reverse('dashboard-admin-notifications-detail', kwargs={'pk': str(self.notif1.id)})
        res_del = self.client.delete(url_del)
        self.assertEqual(res_del.status_code, status.HTTP_403_FORBIDDEN)

    def test_permissions_unauthenticated(self):
        self.client.credentials()  # Clear auth
        res = self.client.get(self.list_url)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_auto_notification_on_report_submission(self):
        # A user reports another user
        report_url = reverse('report-create')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.user_token}')
        payload = {
            "reported_user_id": str(self.admin.id),
            "reason": "Harassment in chat",
            "details": "User was rude during coaching."
        }
        res = self.client.post(report_url, payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        # Check AdminNotification was automatically created
        notif = AdminNotification.objects.filter(
            notification_type=AdminNotification.NotificationType.REPORT,
            target_id=str(res.data['id'])
        ).first()
        self.assertIsNotNone(notif)
        self.assertIn("Harassment in chat", notif.title)
        self.assertEqual(notif.metadata['reason'], "Harassment in chat")

    def test_auto_notification_on_role_selection(self):
        # New user selects coach role
        new_user = User.objects.create_user(
            email="brand_new_coach@example.com",
            password="Password@123"
        )
        token = str(AccessToken.for_user(new_user))
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        select_role_url = reverse('select_role')
        res = self.client.post(select_role_url, {"role": "coach"}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # Check AdminNotification was automatically created
        notif = AdminNotification.objects.filter(
            notification_type=AdminNotification.NotificationType.COACH_APPLICATION,
            title__contains="brand_new_coach@example.com"
        ).first()
        self.assertIsNotNone(notif)
        self.assertIn("brand_new_coach@example.com", notif.message)

    def test_auto_notification_on_payout_request(self):
        from apps.coaches.models import CoachProfile, CoachWallet, CoachStripeAccount
        from apps.coaches.services.wallet import create_payout_request

        coach_user = User.objects.create_user(
            email="payout_coach@example.com",
            password="Password@123",
            role=User.Roles.COACH
        )
        profile = CoachProfile.objects.create(user=coach_user, name="Coach Mike")
        CoachStripeAccount.objects.create(coach=profile, payouts_enabled=True, stripe_account_id="acct_test123")
        wallet = CoachWallet.objects.create(coach=profile, withdrawable_balance=Decimal('500.00'))

        payout = create_payout_request(profile, Decimal('150.00'))

        notif = AdminNotification.objects.filter(
            notification_type=AdminNotification.NotificationType.PAYOUT_REQUEST,
            target_id=str(payout.id)
        ).first()
        self.assertIsNotNone(notif)
        self.assertIn("$150.00", notif.title)
        self.assertIn("Coach Mike", notif.message)






















