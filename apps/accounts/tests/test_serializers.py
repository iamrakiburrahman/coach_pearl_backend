from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from rest_framework.test import APIClient
from rest_framework.renderers import JSONRenderer
from apps.accounts.serializers import SimpleUserSerializer, UserSerializer
from apps.user.models import UserProfile
from apps.coaches.models import CoachProfile

User = get_user_model()


class SimpleUserSerializerTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.request = self.factory.get('/api/v1/test/')

        self.user = User.objects.create_user(
            email="regular_user@example.com",
            password="testpassword123",
            role="user"
        )
        self.user_profile = UserProfile.objects.create(
            user=self.user,
            full_name="Regular User",
            avatar="avatars/user_avatar.jpg",
            bio="User bio description"
        )

        self.coach_user = User.objects.create_user(
            email="coach_user@example.com",
            password="testpassword123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Pearl",
            avatar="coach_avatars/coach_avatar.jpg",
            bio="Coach bio description"
        )

    def test_user_profile_avatar_absolute_path_with_context(self):
        serializer = SimpleUserSerializer(self.user, context={'request': self.request})
        data = serializer.data

        self.assertEqual(data['id'], str(self.user.id))
        self.assertEqual(data['email'], self.user.email)
        self.assertEqual(data['role'], 'user')
        self.assertIsNotNone(data['profile_data'])
        self.assertEqual(data['profile_data']['full_name'], 'Regular User')
        self.assertEqual(data['profile_data']['bio'], 'User bio description')
        self.assertEqual(
            data['profile_data']['avatar'],
            'http://testserver/media/avatars/user_avatar.jpg'
        )

    def test_coach_profile_avatar_absolute_path_with_context(self):
        serializer = SimpleUserSerializer(self.coach_user, context={'request': self.request})
        data = serializer.data

        self.assertEqual(data['id'], str(self.coach_user.id))
        self.assertEqual(data['email'], self.coach_user.email)
        self.assertEqual(data['role'], 'coach')
        self.assertIsNotNone(data['profile_data'])
        self.assertEqual(data['profile_data']['full_name'], 'Coach Pearl')
        self.assertEqual(data['profile_data']['bio'], 'Coach bio description')
        self.assertEqual(
            data['profile_data']['avatar'],
            'http://testserver/media/coach_avatars/coach_avatar.jpg'
        )

    def test_user_without_avatar_returns_none(self):
        self.user_profile.avatar = None
        self.user_profile.save()

        serializer = SimpleUserSerializer(self.user, context={'request': self.request})
        data = serializer.data
        self.assertIsNone(data['profile_data']['avatar'])

    def test_external_absolute_url_kept_intact(self):
        self.user_profile.avatar = "https://cdn.example.com/photos/avatar.png"
        self.user_profile.save()

        serializer = SimpleUserSerializer(self.user, context={'request': self.request})
        data = serializer.data
        self.assertEqual(
            data['profile_data']['avatar'],
            'https://cdn.example.com/photos/avatar.png'
        )

    def test_avatar_without_request_context_uses_backend_url_fallback(self):
        # Even without request in context, an absolute path is generated using BACKEND_URL fallback
        serializer = SimpleUserSerializer(self.user)
        data = serializer.data

        self.assertTrue(
            data['profile_data']['avatar'].startswith(('http://', 'https://')),
            f"Expected absolute URL but got: {data['profile_data']['avatar']}"
        )
        self.assertIn('/media/avatars/user_avatar.jpg', data['profile_data']['avatar'])

    def test_user_without_profile_returns_none_profile_data(self):
        user_no_profile = User.objects.create_user(
            email="noprofile@example.com",
            password="testpassword123",
            role="user"
        )
        serializer = SimpleUserSerializer(user_no_profile, context={'request': self.request})
        self.assertIsNone(serializer.data['profile_data'])

    def test_strict_api_response_format_unaltered(self):
        serializer = SimpleUserSerializer(self.user, context={'request': self.request})
        data = serializer.data

        expected_top_keys = {'id', 'email', 'role', 'profile_data'}
        self.assertEqual(set(data.keys()), expected_top_keys)

        expected_profile_keys = {'full_name', 'avatar', 'bio'}
        self.assertEqual(set(data['profile_data'].keys()), expected_profile_keys)


class UserSerializerTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.request = self.factory.get('/api/v1/accounts/profile/')

        self.coach_user = User.objects.create_user(
            email="coach_no_avatar@example.com",
            password="testpassword123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Unset Avatar",
            bio="Coach bio"
        )

        self.regular_user = User.objects.create_user(
            email="user_no_avatar@example.com",
            password="testpassword123",
            role="user"
        )
        self.user_profile = UserProfile.objects.create(
            user=self.regular_user,
            full_name="Regular User Unset Avatar",
            bio="User bio"
        )

    def test_coach_without_avatar_serialization_and_render(self):
        serializer = UserSerializer(self.coach_user, context={'request': self.request})
        data = serializer.data
        self.assertEqual(data['profile_data']['role'], 'coach')
        self.assertIsNone(data['profile_data']['avatar'])
        # Ensure JSON rendering does not raise ValueError
        rendered = JSONRenderer().render(data)
        self.assertIn(b'"avatar":null', rendered)

    def test_user_without_avatar_serialization_and_render(self):
        serializer = UserSerializer(self.regular_user, context={'request': self.request})
        data = serializer.data
        self.assertEqual(data['profile_data']['role'], 'user')
        self.assertIsNone(data['profile_data']['avatar'])
        rendered = JSONRenderer().render(data)
        self.assertIn(b'"avatar":null', rendered)

    def test_coach_with_avatar_absolute_url(self):
        self.coach_profile.avatar = "coach_avatars/test.jpg"
        self.coach_profile.save()

        serializer = UserSerializer(self.coach_user, context={'request': self.request})
        data = serializer.data
        self.assertEqual(
            data['profile_data']['avatar'],
            'http://testserver/media/coach_avatars/test.jpg'
        )

    def test_profile_api_endpoint_coach_without_avatar(self):
        client = APIClient()
        client.force_authenticate(user=self.coach_user)
        response = client.get('/api/v1/accounts/profile/')
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data['profile_data']['avatar'])

    def test_user_and_coach_cannot_change_email(self):
        client = APIClient()

        # User cannot change email
        client.force_authenticate(user=self.regular_user)
        user_resp = client.patch(
            '/api/v1/accounts/profile/update/',
            {'email': 'new_user_email@example.com'},
            format='json',
        )
        self.assertEqual(user_resp.status_code, 400)
        self.regular_user.refresh_from_db()
        self.assertNotEqual(self.regular_user.email, 'new_user_email@example.com')

        # Coach cannot change email
        client.force_authenticate(user=self.coach_user)
        coach_resp = client.patch(
            '/api/v1/accounts/profile/update/',
            {'email': 'new_coach_email@example.com'},
            format='json',
        )
        self.assertEqual(coach_resp.status_code, 400)
        self.coach_user.refresh_from_db()
        self.assertNotEqual(self.coach_user.email, 'new_coach_email@example.com')
