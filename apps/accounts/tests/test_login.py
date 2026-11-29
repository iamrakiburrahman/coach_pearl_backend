from django.contrib.auth import get_user_model
from django.urls import reverse
from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework import status
from apps.accounts.utils import check_otp, use_otp
from apps.user.models import UserProfile

User = get_user_model()

class LoginAPITest(APITestCase):
    def setUp(self):
        self.login_url = reverse('login')
        self.dashboard_login_url = reverse('dashboard-login')
        self.register_url = reverse('register')
        self.password = "SecurePassword@123"

        self.user = User.objects.create_user(
            email="regular_dev_user@example.com",
            password=self.password,
            role="user",
            is_active=True
        )
        UserProfile.objects.create(
            user=self.user,
            full_name="Dev User",
            status="active"
        )

        self.admin = User.objects.create_superuser(
            email="admin_dev@example.com",
            password="adminpassword"
        )

    def test_user_login_success(self):
        resp = self.client.post(self.login_url, {
            "email": self.user.email,
            "password": self.password
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", resp.data)
        self.assertIn("refresh", resp.data)

    @override_settings(DEBUG=True)
    def test_inactive_user_auto_activated_in_debug(self):
        inactive_user = User.objects.create_user(
            email="inactive_dev@example.com",
            password=self.password,
            role="user",
            is_active=False
        )
        resp = self.client.post(self.login_url, {
            "email": inactive_user.email,
            "password": self.password
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", resp.data)
        inactive_user.refresh_from_db()
        self.assertTrue(inactive_user.is_active)

    @override_settings(DEBUG=True)
    def test_dev_otp_bypass(self):
        self.assertTrue(check_otp(self.user, "1234"))
        self.assertTrue(use_otp(self.user, "1234"))

    @override_settings(DEBUG=True)
    def test_register_includes_dev_otp_in_debug(self):
        resp = self.client.post(self.register_url, {
            "email": "new_dev_signup@example.com",
            "password": "Password@123"
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("dev_otp", resp.data)
        self.assertEqual(resp.data.get("dev_bypass_otp"), "1234")

    def test_dashboard_admin_login(self):
        resp = self.client.post(self.dashboard_login_url, {
            "email": self.admin.email,
            "password": "adminpassword"
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", resp.data)
        self.assertEqual(resp.data.get("role"), "admin")
