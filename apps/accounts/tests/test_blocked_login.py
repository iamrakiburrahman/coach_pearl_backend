from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from apps.user.models import UserProfile
from apps.coaches.models import CoachProfile

User = get_user_model()

class BlockedAccountLoginAPITest(APITestCase):
    def setUp(self):
        self.login_url = reverse('login')
        self.password = "StrongPassword@123"

        # Active regular user
        self.active_user = User.objects.create_user(
            email="active_user@example.com",
            password=self.password,
            role="user"
        )
        self.active_profile = UserProfile.objects.create(
            user=self.active_user,
            full_name="Active User",
            status="active"
        )

        # Blocked regular user
        self.blocked_user = User.objects.create_user(
            email="blocked_user@example.com",
            password=self.password,
            role="user"
        )
        self.blocked_profile = UserProfile.objects.create(
            user=self.blocked_user,
            full_name="Blocked User",
            status="blocked"
        )

        # Blocked coach
        self.blocked_coach_user = User.objects.create_user(
            email="blocked_coach@example.com",
            password=self.password,
            role="coach"
        )
        self.blocked_coach_profile = CoachProfile.objects.create(
            user=self.blocked_coach_user,
            name="Blocked Coach",
            status="blocked"
        )

    def test_active_user_can_login(self):
        resp = self.client.post(self.login_url, {
            "email": self.active_user.email,
            "password": self.password
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", resp.data)

    def test_blocked_user_cannot_login(self):
        resp = self.client.post(self.login_url, {
            "email": self.blocked_user.email,
            "password": self.password
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("ACCOUNT_BLOCKED", str(resp.data))

    def test_blocked_coach_cannot_login(self):
        resp = self.client.post(self.login_url, {
            "email": self.blocked_coach_user.email,
            "password": self.password
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("ACCOUNT_BLOCKED", str(resp.data))
