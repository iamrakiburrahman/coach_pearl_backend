from django.core.management.base import BaseCommand
from django.db import transaction
from django.contrib.auth import get_user_model
from apps.user.models import UserProfile, Onboarding
from apps.coaches.models import CoachProfile

User = get_user_model()

class Command(BaseCommand):
    help = "Create or reset standard developer/testing credentials for admin, user, and coach."

    def handle(self, *args, **options):
        self.stdout.write("Setting up standard development accounts...")

        with transaction.atomic():
            # 1. Admin account (for Next.js web dashboard at http://localhost:3000)
            admin_user, _ = User.objects.get_or_create(email="admin@mail.com")
            admin_user.set_password("admin")
            admin_user.role = User.Roles.ADMIN
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.is_active = True
            admin_user.save()
            self.stdout.write(self.style.SUCCESS("✓ Admin: admin@mail.com / admin"))

            rakib_user, _ = User.objects.get_or_create(email="rakibhassan305@gmail.com")
            rakib_user.set_password("admin")
            rakib_user.role = User.Roles.ADMIN
            rakib_user.is_staff = True
            rakib_user.is_superuser = True
            rakib_user.is_active = True
            rakib_user.save()
            self.stdout.write(self.style.SUCCESS("✓ Admin: rakibhassan305@gmail.com / admin"))

            # 2. Regular User account (for mobile app / API)
            user_account, _ = User.objects.get_or_create(email="user@mail.com")
            user_account.set_password("password123")
            user_account.role = User.Roles.USER
            user_account.is_active = True
            user_account.save()

            user_profile, _ = UserProfile.objects.get_or_create(user=user_account)
            user_profile.full_name = "Test User"
            user_profile.gender = UserProfile.Genders.MALE
            user_profile.age_group = UserProfile.AgeGroups.AGE_25_34
            user_profile.bio = "Standard test user for mobile app and API testing."
            user_profile.profile_completed = True
            user_profile.status = UserProfile.ProfileStatus.ACTIVE
            user_profile.save()

            onboarding, _ = Onboarding.objects.get_or_create(user_profile=user_profile)
            onboarding.support_goal = "heal_breakup"
            onboarding.relationship_duration = "1-3_years"
            onboarding.breakup_duration = "1-3_months"
            onboarding.contact_status = "no_contact"
            onboarding.main_struggle = "overthinking"
            onboarding.emotional_state = "sad"
            onboarding.thoughts = "Trying to cope with breakup and stay strong."
            onboarding.save()
            self.stdout.write(self.style.SUCCESS("✓ User: user@mail.com / password123"))

            # 3. Coach account (for mobile app coach mode / API)
            coach_account, _ = User.objects.get_or_create(email="coach@mail.com")
            coach_account.set_password("password123")
            coach_account.role = User.Roles.COACH
            coach_account.is_active = True
            coach_account.save()

            coach_profile, _ = CoachProfile.objects.get_or_create(user=coach_account)
            coach_profile.name = "Coach Demo"
            coach_profile.location = "New York, USA"
            coach_profile.description = "Experienced relationship and mindset coach."
            coach_profile.verified = True
            coach_profile.status = CoachProfile.CoachStatus.APPROVED
            coach_profile.years_of_experience = 5
            coach_profile.expertise_level = "Expert"
            coach_profile.bio = "Certified coach helping clients recover and rebuild."
            coach_profile.save()
            self.stdout.write(self.style.SUCCESS("✓ Coach: coach@mail.com / password123"))

            # 4. Reset existing accounts if present
            if User.objects.filter(email="nigemek991@dvdee.com").exists():
                u = User.objects.get(email="nigemek991@dvdee.com")
                u.set_password("password123")
                u.is_active = True
                u.save()
                self.stdout.write(self.style.SUCCESS("✓ Existing User: nigemek991@dvdee.com / password123"))

            if User.objects.filter(email="jehav66402@dsmspaces.com").exists():
                c = User.objects.get(email="jehav66402@dsmspaces.com")
                c.set_password("password123")
                c.is_active = True
                c.save()
                cp = getattr(c, 'coach_profile', None)
                if cp:
                    cp.status = CoachProfile.CoachStatus.APPROVED
                    cp.verified = True
                    cp.save()
                self.stdout.write(self.style.SUCCESS("✓ Existing Coach: jehav66402@dsmspaces.com / password123"))

        self.stdout.write(self.style.SUCCESS("\nAll development accounts ready for easy login!"))
