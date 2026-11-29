from django.test import TestCase
from django.core.management import call_command
from django.contrib.auth import get_user_model
from apps.user.models import UserProfile, Onboarding
from apps.accounts.services.profile import is_profile_complete

User = get_user_model()

class CreateRandomUsersCommandTest(TestCase):
    def test_command_creates_10_users_by_default(self):
        # Record initial counts
        initial_user_count = User.objects.count()
        initial_profile_count = UserProfile.objects.count()
        initial_onboarding_count = Onboarding.objects.count()

        # Run command without arguments (default count is 10)
        call_command('create_random_users')

        # Check that 10 users were created
        self.assertEqual(User.objects.count(), initial_user_count + 10)
        self.assertEqual(UserProfile.objects.count(), initial_profile_count + 10)
        self.assertEqual(Onboarding.objects.count(), initial_onboarding_count + 10)

        # Check details of created users
        created_users = User.objects.order_by('-created_at')[:10]
        for user in created_users:
            self.assertTrue(user.is_active)
            self.assertEqual(user.role, User.Roles.USER)
            self.assertTrue(hasattr(user, 'profile'))
            self.assertTrue(hasattr(user.profile, 'onboarding'))
            self.assertTrue(is_profile_complete(user))

    def test_command_respects_count_argument(self):
        initial_user_count = User.objects.count()

        # Run command with --count 3
        call_command('create_random_users', count=3)

        # Check that 3 users were created
        self.assertEqual(User.objects.count(), initial_user_count + 3)


class SetupDevUsersCommandTest(TestCase):
    def test_setup_dev_users_creates_and_resets_accounts(self):
        call_command('setup_dev_users')

        # Admin user
        admin = User.objects.get(email="admin@mail.com")
        self.assertTrue(admin.check_password("admin"))
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertEqual(admin.role, User.Roles.ADMIN)

        # Regular user
        user = User.objects.get(email="user@mail.com")
        self.assertTrue(user.check_password("password123"))
        self.assertEqual(user.role, User.Roles.USER)
        self.assertTrue(user.is_active)
        self.assertTrue(hasattr(user, 'profile'))

        # Coach user
        coach = User.objects.get(email="coach@mail.com")
        self.assertTrue(coach.check_password("password123"))
        self.assertEqual(coach.role, User.Roles.COACH)
        self.assertTrue(coach.is_active)
        self.assertTrue(hasattr(coach, 'coach_profile'))

