from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import User, OTP

@admin.register(User)
class UserAdmin(ModelAdmin):
    list_display = ('email', 'is_active', 'is_staff')
    search_fields = ('email',)
    list_filter = ('is_active', 'is_staff')
    ordering = ('email',)


@admin.register(OTP)
class OTPAdmin(ModelAdmin):
    list_display = ('user', 'code', 'purpose', 'is_used', 'created_at', 'expires_at')
    list_filter = ('is_used', 'purpose', 'created_at')
    search_fields = ('user__email', 'code')

