import random
import string
from django.core.management.base import BaseCommand
from django.db import transaction
from django.contrib.auth import get_user_model
from apps.coaches.models import CoachProfile, Availability, Unavailability, Service
from apps.coaches.enums import Specialty, CoachingStyle

User = get_user_model()

class Command(BaseCommand):
    help = "Create active coaches with random profiles, availabilities, and services."

    def add_arguments(self, parser):
        parser.add_argument(
            '--count',
            type=int,
            default=10,
            help='Number of random coaches to create (default is 10)'
        )

    def handle(self, *args, **options):
        count = options['count']
        self.stdout.write(f"Starting to create {count} active coaches...")

        first_names = ["Emma", "Liam", "Olivia", "Noah", "Ava", "Oliver", "Sophia", "Elijah", "Isabella", "James"]
        last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez"]
        locations = ["New York, USA", "London, UK", "Toronto, Canada", "Berlin, Germany", "Sydney, Australia"]

        created_count = 0
        for i in range(count):
            try:
                # Generate unique email
                while True:
                    random_str = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
                    email = f"coach_{random_str}@{random.choice(['example.com', 'test.com', 'coachpearl.com'])}"
                    if not User.objects.filter(email=email).exists():
                        break

                # Generate unique username
                username = f"coach_{random_str}"

                first_name = random.choice(first_names)
                last_name = random.choice(last_names)
                full_name = f"{first_name} {last_name}"

                with transaction.atomic():
                    # Create User
                    user = User.objects.create_user(
                        email=email,
                        username=username,
                        password="Password@123",
                        role=User.Roles.COACH,
                        is_active=True,
                    )

                    # Determine specialties & styles
                    specialties_list = random.sample(Specialty.values, k=random.randint(1, 3))
                    styles_list = random.sample(CoachingStyle.values, k=random.randint(1, 2))

                    # Create CoachProfile
                    coach_profile = CoachProfile.objects.create(
                        user=user,
                        name=full_name,
                        location=random.choice(locations),
                        description=f"Hi, I am Coach {first_name}. I specialize in helping clients achieve their relationship and personal growth goals.",
                        rating=round(random.uniform(4.2, 5.0), 2),
                        total_reviews=random.randint(5, 45),
                        verified=True,
                        specialties=specialties_list,
                        coaching_styles=styles_list,
                        years_of_experience=random.randint(2, 12),
                        elevator_pitch="Guiding you to rebuild relationships, overcome anxiety, and find personal growth.",
                        bio="A deeper dive into my philosophy: using structured, data-driven, or empathetic approaches to help you heal and move forward.",
                        per_minute_rate=random.choice([1.50, 2.00, 2.50, 3.00]),
                        per_text_rate=random.choice([0.50, 0.75, 1.00]),
                        cancellation_policy="Cancellations are accepted up to 24 hours prior to the scheduled booking.",
                        cancellation_prior="24h",
                        profile_completed=True,
                    )

                    # Create default Availabilities
                    days = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY"]
                    selected_days = random.sample(days, k=3)
                    for day in selected_days:
                        Availability.objects.create(
                            coach=coach_profile,
                            day_of_week=day,
                            start_time="09:00:00",
                            end_time="17:00:00"
                        )

                    # Create default Unavailability
                    Unavailability.objects.create(
                        coach=coach_profile,
                        start_date="2026-12-25",
                        end_date="2026-12-26",
                        start_time="00:00:00",
                        end_time="23:59:59"
                    )

                    # Create default Services
                    Service.objects.create(
                        coach=coach_profile,
                        title="30-min Introductory Call",
                        description="A quick chat to outline your goals.",
                        duration=30,
                        price=50.00,
                        is_active=True
                    )
                    Service.objects.create(
                        coach=coach_profile,
                        title="60-min Deep Dive Session",
                        description="A comprehensive session analyzing your situation.",
                        duration=60,
                        price=90.00,
                        is_active=True
                    )

                created_count += 1
                self.stdout.write(self.style.SUCCESS(f"Successfully created coach: {email}"))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Failed to create coach {i+1}: {str(e)}"))

        self.stdout.write(self.style.SUCCESS(f"Total active coaches created: {created_count}"))
