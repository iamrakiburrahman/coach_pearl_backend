from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import UserProfile, Onboarding, Timer, Journal

@admin.register(UserProfile)
class UserProfileAdmin(ModelAdmin):
    list_display = ('id', 'user', 'full_name', 'gender', 'age_group', 'profile_completed', 'created_at')
    list_filter = ('gender', 'age_group', 'profile_completed', 'created_at')
    search_fields = ('user__email', 'full_name')

@admin.register(Onboarding)
class OnboardingAdmin(ModelAdmin):
    list_display = ('user_profile', 'support_goal', 'relationship_duration', 'breakup_duration', 'contact_status', 'main_struggle', 'emotional_state')
    list_filter = ('support_goal', 'relationship_duration', 'breakup_duration', 'contact_status', 'main_struggle', 'emotional_state')
    search_fields = ('user_profile__user__email',)

@admin.register(Timer)
class TimerAdmin(ModelAdmin):
    list_display = ('id', 'user_profile', 'duration', 'completed', 'started_at', 'ended_at')
    list_filter = ('completed', 'started_at')
    search_fields = ('user_profile__user__email',)

@admin.register(Journal)
class JournalAdmin(ModelAdmin):
    list_display = ('id', 'user_profile', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('user_profile__user__email', 'content')

