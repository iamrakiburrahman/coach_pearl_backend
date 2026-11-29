import random
import string
from django.core.management.base import BaseCommand
from django.db import transaction
from django.contrib.auth import get_user_model
from apps.user.models import UserProfile, Onboarding
from apps.user.enums import (
    SupportGoal,
    RelationshipDuration,
    BreakupDuration,
    ContactStatus,
    MainStruggle,
    EmotionalState,
)

User = get_user_model()

class Command(BaseCommand):
    help = "Create 10 active users with random emails, profiles, and onboarding data."

    def add_arguments(self, parser):
        parser.add_argument(
            '--count',
            type=int,
            default=10,
            help='Number of random users to create (default is 10)'
        )

    def handle(self, *args, **options):
        count = options['count']
        self.stdout.write(f"Starting to create {count} active users...")

        first_names = ["Emma", "Liam", "Olivia", "Noah", "Ava", "Oliver", "Sophia", "Elijah", "Isabella", "James"]
        last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez"]

        created_count = 0
        for i in range(count):
            try:
                # Generate unique email
                while True:
                    random_str = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
                    email = f"user_{random_str}@{random.choice(['example.com', 'test.com', 'coachpearl.com'])}"
                    if not User.objects.filter(email=email).exists():
                        break

                # Generate unique username
                username = f"user_{random_str}"

                first_name = random.choice(first_names)
                last_name = random.choice(last_names)
                full_name = f"{first_name} {last_name}"

                with transaction.atomic():
                    # Create User
                    user = User.objects.create_user(
                        email=email,
                        username=username,
                        password="Password@123",
                        role=User.Roles.USER,
                        is_active=True,
                    )

                    # Create UserProfile
                    user_profile = UserProfile.objects.create(
                        user=user,
                        full_name=full_name,
                        gender=random.choice(UserProfile.Genders.values),
                        age_group=random.choice(UserProfile.AgeGroups.values),
                        bio=f"Hello! I am {full_name} and I am looking for some support.",
                        profile_completed=True,
                    )

                    # Create Onboarding
                    Onboarding.objects.create(
                        user_profile=user_profile,
                        support_goal=random.choice(SupportGoal.values),
                        thoughts=f"My relationship with my ex was complex. I am trying to cope with the breakup and find peace.",
                        relationship_duration=random.choice(RelationshipDuration.values),
                        breakup_duration=random.choice(BreakupDuration.values),
                        contact_status=random.choice(ContactStatus.values),
                        main_struggle=random.choice(MainStruggle.values),
                        emotional_state=random.choice(EmotionalState.values),
                    )

                created_count += 1
                self.stdout.write(self.style.SUCCESS(f"Successfully created user: {email}"))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Failed to create user {i+1}: {str(e)}"))

        self.stdout.write(self.style.SUCCESS(f"Total active users created: {created_count}"))
