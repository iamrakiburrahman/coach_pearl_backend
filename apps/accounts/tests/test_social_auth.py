from unittest.mock import MagicMock, patch
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.user.models import UserProfile

User = get_user_model()


class GoogleLoginAPITests(APITestCase):
    def setUp(self):
        self.url = reverse("google_login")

    def _mock_response(self, status_code: int, payload: dict):
        resp = MagicMock()
        resp.status_code = status_code
        resp.json.return_value = payload
        return resp

    @patch("apps.accounts.services.social_auth.requests.get")
    def test_google_login_creates_new_active_user_and_returns_tokens(self, mock_get):
        mock_get.return_value = self._mock_response(
            200,
            {
                "email": "NewGoogleUser@example.com",
                "email_verified": "true",
                "name": "Google User",
            },
        )
        res = self.client.post(self.url, {"id_token": "valid_id_token"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)
        self.assertTrue(res.data["is_new_user"])

        user = User.objects.get(email="newgoogleuser@example.com")
        self.assertTrue(user.is_active)
        self.assertFalse(user.has_usable_password())

    @patch("apps.accounts.services.social_auth.requests.get")
    def test_google_login_existing_user_returns_tokens(self, mock_get):
        existing = User.objects.create_user(email="existing@example.com", password="pw")
        existing.is_active = False
        existing.save(update_fields=["is_active"])

        mock_get.return_value = self._mock_response(
            200,
            {"email": "existing@example.com", "email_verified": True},
        )
        res = self.client.post(self.url, {"id_token": "valid_id_token"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data["is_new_user"])
        existing.refresh_from_db()
        self.assertTrue(existing.is_active)

    @patch("apps.accounts.services.social_auth.requests.get")
    def test_google_login_rejects_unverified_email(self, mock_get):
        mock_get.return_value = self._mock_response(
            200,
            {"email": "unverified@example.com", "email_verified": False},
        )
        res = self.client.post(self.url, {"id_token": "unverified_token"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.accounts.services.social_auth.requests.get")
    def test_google_login_rejects_blocked_user(self, mock_get):
        user = User.objects.create_user(email="blocked@example.com", password="pw")
        user.is_active = True
        user.save(update_fields=["is_active"])
        UserProfile.objects.create(user=user, full_name="Blocked", status="blocked")

        mock_get.return_value = self._mock_response(
            200,
            {"email": "blocked@example.com", "email_verified": True},
        )
        res = self.client.post(self.url, {"id_token": "valid_token"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.accounts.services.social_auth.requests.get")
    def test_google_login_rejects_admin_user(self, mock_get):
        admin = User.objects.create_user(email="admin@example.com", password="pw", is_staff=True)
        admin.is_active = True
        admin.save(update_fields=["is_active"])

        mock_get.return_value = self._mock_response(
            200,
            {"email": "admin@example.com", "email_verified": True},
        )
        res = self.client.post(self.url, {"id_token": "valid_token"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_google_login_requires_token(self):
        res = self.client.post(self.url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
