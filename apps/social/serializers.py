from rest_framework import serializers
from .models import Post, PostMedia, Story, Like, Comment
from apps.user.serializers import SimpleUserProfileSerializer
from apps.accounts.serializers import SimpleUserSerializer
from .services.file_type import is_supported_file_type
from .services.posts import is_user_group_admin_for_post

from apps.groups.services.anonymous import get_author_representation, resolve_group_for_comment

class PostMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostMedia
        fields = ['id', 'post', 'file', 'media_type', 'sort_order']
        read_only_fields = ['id', 'post']

class PostSerializer(serializers.ModelSerializer):
    media = PostMediaSerializer(many=True, read_only=True)
    user = SimpleUserSerializer(read_only=True)
    author = serializers.SerializerMethodField()
    is_anonymous = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    is_group_admin = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = [
            'id', 'user', 'author', 'caption', 'media', 'like_count',
            'comment_count', 'is_anonymous', 'is_owner', 'is_group_admin',
            'can_delete', 'created_at'
        ]
        read_only_fields = [
            'id', 'user', 'author', 'is_anonymous', 'is_owner',
            'is_group_admin', 'can_delete', 'created_at'
        ]

    def _get_anonymous_group_post(self, instance):
        if hasattr(instance, '_anonymous_group_post'):
            return instance._anonymous_group_post
        group_post = None
        group_posts = getattr(instance, 'group_posts', None)
        if group_posts is not None:
            try:
                for gp in group_posts.all():
                    if gp.is_anonymous:
                        group_post = gp
                        break
            except Exception:
                pass
        if not group_post:
            from apps.groups.models import GroupPost
            group_post = GroupPost.objects.filter(post=instance, is_anonymous=True).select_related('group').first()
        instance._anonymous_group_post = group_post
        return group_post

    def get_is_anonymous(self, instance):
        return self._get_anonymous_group_post(instance) is not None

    def get_author(self, instance):
        group_post = self._get_anonymous_group_post(instance)
        if group_post:
            return get_author_representation(
                user=instance.user,
                group=group_post.group,
                is_anonymous=True
            )
        return get_author_representation(
            user=instance.user,
            group=None,
            is_anonymous=False
        )

    def get_is_owner(self, instance) -> bool:
        request = self.context.get('request')
        if not request or not getattr(request, 'user', None) or not request.user.is_authenticated:
            return False
        return instance.user_id == request.user.id

    def get_is_group_admin(self, instance) -> bool:
        request = self.context.get('request')
        user = getattr(request, 'user', None) if request else None
        return is_user_group_admin_for_post(instance, user)

    def get_can_delete(self, instance) -> bool:
        return self.get_is_owner(instance) or self.get_is_group_admin(instance)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if self.get_is_anonymous(instance):
            ret['user'] = None
        return ret

class CommentSerializer(serializers.ModelSerializer):
    user = SimpleUserSerializer(read_only=True)
    author = serializers.SerializerMethodField()
    is_anonymous = serializers.BooleanField(required=False, default=False)
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = ['id', 'user', 'author', 'parent', 'post', 'content', 'is_anonymous', 'is_owner', 'created_at']
        read_only_fields = ['id', 'post', 'author', 'is_owner', 'created_at']
        extra_kwargs = {
            'user': {'required': False},
            'parent': {'required': False, 'allow_null': True},
            'is_anonymous': {'required': False},
        }

    def get_is_owner(self, instance) -> bool:
        request = self.context.get('request')
        if not request or not getattr(request, 'user', None) or not request.user.is_authenticated:
            return False
        return instance.user_id == request.user.id

    def get_author(self, instance):
        group = resolve_group_for_comment(instance)
        return get_author_representation(
            user=instance.user,
            group=group,
            is_anonymous=instance.is_anonymous
        )

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if instance.is_anonymous:
            ret['user'] = None
        return ret

class StorySerializer(serializers.ModelSerializer):
    user = SimpleUserSerializer(read_only=True)
    class Meta:
        model = Story
        fields = ['id', 'user', 'media', 'media_type', 'expires_at', 'view_count', 'created_at']
        read_only_fields = ['id', 'user', 'user_profile', 'view_count', 'created_at']
        extra_kwargs = {
            "media_type": {"required": False},
            "expires_at": {"required": False}
        }
    def validate_media(self, value):
        file_name = value.name
        if not is_supported_file_type(file_name):
            raise serializers.ValidationError("File type not supported.")
        return value
