import os
from django.conf import settings
from rest_framework import serializers
from .models import User
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .utils import send_otp_email, build_absolute_avatar_url, AbsoluteAvatarField
from .services.profile import get_profile_stats as get_stats

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        email = attrs.get(self.username_field)

        try:
            user = User.objects.get(email=email)
            if user.is_staff or user.is_superuser:
                raise serializers.ValidationError({
                    'detail': 'Admin users cannot log in through this endpoint.',
                    'code': 'ADMIN_LOGIN_NOT_ALLOWED'
                })
            profile = getattr(user, 'profile', None)
            coach_profile = getattr(user, 'coach_profile', None)
            if (profile and profile.status == 'blocked') or (coach_profile and coach_profile.status == 'blocked'):
                raise serializers.ValidationError({
                    'detail': 'Your account has been suspended or blocked.',
                    'code': 'ACCOUNT_BLOCKED'
                })
            if not user.is_active:
                if getattr(settings, 'DEBUG', False) and user.check_password(attrs.get('password')):
                    user.is_active = True
                    user.save(update_fields=['is_active'])
                else:
                    send_otp_email(user)
                    raise serializers.ValidationError({
                        'detail': 'Account is not active. An OTP has been sent to your email for verification.',
                        'code': 'EMAIL_NOT_VERIFIED'
                    })
        except User.DoesNotExist:
            pass  # Let super().validate() handle it

        # Don't let admin login with this serializer

        return super().validate(attrs)

class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'email', 'password']
    def create(self, validated_data):
        user = User.objects.create_user(
            email=validated_data['email'],
        )
        user.set_password(validated_data['password'])
        user.is_active = False  # User will be activated after email verification
        user.save()
        
        return user

class VerifyEmailSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6)


class GoogleLoginSerializer(serializers.Serializer):
    id_token = serializers.CharField(required=False, allow_blank=True)
    access_token = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        id_tok = (attrs.get("id_token") or "").strip()
        acc_tok = (attrs.get("access_token") or "").strip()
        if not id_tok and not acc_tok:
            raise serializers.ValidationError(
                {"detail": "A Google id_token or access_token is required."}
            )
        return attrs

class ResetPasswordConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6)
    new_password = serializers.CharField(write_only=True)

class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)
    
    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError("New passwords do not match")
        return data
    
def _build_absolute_avatar_url(avatar, context=None):
    return build_absolute_avatar_url(avatar, context=context)


class UserSerializer(serializers.ModelSerializer):
    profile_data = serializers.SerializerMethodField()
    profile_stats = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'profile_data', 'profile_stats']
        read_only_fields = ['id', 'email']

    def _build_absolute_avatar_url(self, avatar):
        return _build_absolute_avatar_url(avatar, self.context)

    def get_profile_data(self, obj):
        if obj.role == 'user':
            profile = getattr(obj, 'profile', None)
            if profile:
                return {
                    "full_name": profile.full_name,
                    "role": obj.role,
                    "avatar": self._build_absolute_avatar_url(profile.avatar),
                    "bio": profile.bio,
                }
            return None
        elif obj.role == 'coach':
            coach_profile = getattr(obj, 'coach_profile', None)
            if coach_profile:
                return {
                    "full_name": coach_profile.name,
                    "role": obj.role,
                    "avatar": self._build_absolute_avatar_url(coach_profile.avatar),
                    "bio": coach_profile.bio,
                }
            return None
        return None

    def get_profile_stats(self, obj):
        return get_stats(obj)



class SelectRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=[('user', 'User'), ('coach', 'Coach')])

class SimpleUserSerializer(serializers.ModelSerializer):
    profile_data = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'role', 'profile_data']

    def _build_absolute_avatar_url(self, avatar):
        return _build_absolute_avatar_url(avatar, self.context)

    def get_profile_data(self, obj):
        if obj.role == 'user':
            profile = getattr(obj, 'profile', None)
            if profile:
                return {
                    "full_name": profile.full_name,
                    "avatar": self._build_absolute_avatar_url(profile.avatar),
                    "bio": profile.bio,
                }
            return None
        elif obj.role == 'coach':
            coach_profile = getattr(obj, 'coach_profile', None)
            if coach_profile:
                return {
                    "full_name": coach_profile.name,
                    "avatar": self._build_absolute_avatar_url(coach_profile.avatar),
                    "bio": coach_profile.bio,
                }
            return None
        return None


