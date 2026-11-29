from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from apps.user.models import UserProfile
from apps.coaches.models import CoachProfile

User = get_user_model()

class SelectRoleAPITest(APITestCase):
    def setUp(self):
        # Create users for testing
        self.user_without_role = User.objects.create_user(
            email="norole@example.com",
            password="testpassword123"
        )
        self.user_with_role = User.objects.create_user(
            email="withrole@example.com",
            password="testpassword123",
            role="user"
        )
        self.select_role_url = reverse('select_role')

    def test_unauthenticated_cannot_select_role(self):
        response = self.client.post(self.select_role_url, {"role": "user"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_select_role_user_creates_userprofile(self):
        self.client.force_authenticate(user=self.user_without_role)
        
        # Verify no UserProfile exists for this user initially
        self.assertFalse(UserProfile.objects.filter(user=self.user_without_role).exists())
        
        response = self.client.post(self.select_role_url, {"role": "user"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], "user")
        
        # Verify user role is updated in database
        self.user_without_role.refresh_from_db()
        self.assertEqual(self.user_without_role.role, "user")
        
        # Verify UserProfile is created
        self.assertTrue(UserProfile.objects.filter(user=self.user_without_role).exists())

    def test_select_role_coach_creates_coachprofile(self):
        self.client.force_authenticate(user=self.user_without_role)
        
        # Verify no CoachProfile exists for this user initially
        self.assertFalse(CoachProfile.objects.filter(user=self.user_without_role).exists())
        
        response = self.client.post(self.select_role_url, {"role": "coach"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], "coach")
        
        # Verify user role is updated in database
        self.user_without_role.refresh_from_db()
        self.assertEqual(self.user_without_role.role, "coach")
        
        # Verify CoachProfile is created
        self.assertTrue(CoachProfile.objects.filter(user=self.user_without_role).exists())

    def test_cannot_select_role_if_already_set(self):
        self.client.force_authenticate(user=self.user_with_role)
        
        response = self.client.post(self.select_role_url, {"role": "coach"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["detail"], "Role has already been set.")
        
        # Role should not change
        self.user_with_role.refresh_from_db()
        self.assertEqual(self.user_with_role.role, "user")

    def test_cannot_select_invalid_role(self):
        self.client.force_authenticate(user=self.user_without_role)
        
        # Try admin (not allowed via selection)
        response = self.client.post(self.select_role_url, {"role": "admin"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        # Try dummy role
        response = self.client.post(self.select_role_url, {"role": "invalid_role"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        # Role should remain None
        self.user_without_role.refresh_from_db()
        self.assertIsNone(self.user_without_role.role)
