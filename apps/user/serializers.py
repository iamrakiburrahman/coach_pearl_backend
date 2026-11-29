from rest_framework import serializers
from apps.accounts.models import User
from apps.accounts.utils import AbsoluteAvatarField
from .models import Onboarding, UserProfile, Timer, Journal

class SimpleUserProfileSerializer(serializers.ModelSerializer):
    avatar = AbsoluteAvatarField(required=False, allow_null=True)

    class Meta:
        model = UserProfile
        fields = ['full_name', 'avatar', 'user']

class UserProfileSerializer(serializers.ModelSerializer):
    avatar = AbsoluteAvatarField(required=False, allow_null=True)

    class Meta:
        model = UserProfile
        fields = ['full_name', 'gender', 'age_group', 'avatar']


class UserProfileDetailSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source='user.email', read_only=True)
    user_id = serializers.UUIDField(source='user.id', read_only=True)
    avatar = AbsoluteAvatarField(required=False, allow_null=True)

    class Meta:
        model = UserProfile
        fields = [
            'id',
            'user_id',
            'email',
            'full_name',
            'avatar',
            'bio',
            'gender',
            'age_group',
            'profile_completed',
            'status',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'user_id',
            'email',
            'profile_completed',
            'status',
            'created_at',
            'updated_at',
        ]

    def update(self, instance, validated_data):
        from .services.profile import update_user_profile
        return update_user_profile(instance, validated_data)


class UserOnboardingSerializer(serializers.ModelSerializer):
    user_profile = UserProfileSerializer()
    no_contact_days = serializers.IntegerField(write_only=True, required=False)
    class Meta:
        model = Onboarding
        exclude = ['id']

    def update(self, instance, validated_data):
        profile_data = validated_data.pop('user_profile', None)
        validated_data.pop('no_contact_days', None)
        if not isinstance(profile_data, dict):
            profile_data = self.validated_data.get('user_profile', None)

        if isinstance(profile_data, dict):
            profile = instance.user_profile
            if profile:
                for attr, value in profile_data.items():
                    setattr(profile, attr, value)
                profile.save()

        return super().update(instance, validated_data)

    def create(self, validated_data):
        profile_data = validated_data.pop('user_profile', None)
        validated_data.pop('no_contact_days', None)
        profile = profile_data if isinstance(profile_data, UserProfile) else None
        if not isinstance(profile_data, dict):
            profile_data = self.validated_data.get('user_profile', None)

        if not profile:
            request = self.context.get('request')
            if request and hasattr(request.user, 'profile'):
                profile = request.user.profile

        if profile:
            validated_data['user_profile'] = profile
            if isinstance(profile_data, dict):
                for attr, value in profile_data.items():
                    setattr(profile, attr, value)
                profile.save()

        return super().create(validated_data)

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        if instance.user_profile:
            user_profile_data = UserProfileSerializer(instance.user_profile, context=self.context).data
            user_profile_data = {
                'full_name': user_profile_data.get('full_name'),
                'gender': user_profile_data.get('gender'),
                'age_group': user_profile_data.get('age_group'),
                'avatar': user_profile_data.get('avatar'),
            }
        else:
            user_profile_data = {
                'full_name': None,
                'gender': None,
                'age_group': None,
                'avatar': None,
            }
        representation['user_profile'] = user_profile_data
        return representation

class JournalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Journal
        fields = "__all__"
        read_only_fields = ["user_profile"]
