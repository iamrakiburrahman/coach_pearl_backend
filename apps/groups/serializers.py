from rest_framework import serializers
from .models import Group, GroupMembership, GroupPost, GroupReport, GroupInvite, GroupJoinRequest
from apps.accounts.serializers import SimpleUserSerializer
from apps.social.serializers import PostMediaSerializer



class GroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ['id', 'owner', 'cover_image', 'name', 'description', 'member_count', 'privacy', 'created_at']
        read_only_fields = ['id', 'created_at']


class SimpleGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ['id', 'name', 'cover_image', 'description']


class GroupMembershipSerializer(serializers.ModelSerializer):
    user = SimpleUserSerializer(read_only=True)

    class Meta:
        model = GroupMembership
        fields = ['id', 'group', 'user', 'role', 'joined_at']
        read_only_fields = ['id', 'joined_at']
        extra_kwargs = {
            'owner': {'read_only': True},
        }


from apps.groups.services.anonymous import get_author_representation


class GroupPostSerializer(serializers.ModelSerializer):
    post_id = serializers.UUIDField(source='post.id', read_only=True)
    user = SimpleUserSerializer(source='post.user', read_only=True)
    author = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    caption = serializers.CharField(source='post.caption')
    media = PostMediaSerializer(source='post.media', many=True, read_only=True)
    like_count = serializers.IntegerField(source='post.like_count', read_only=True)
    comment_count = serializers.IntegerField(source='post.comment_count', read_only=True)
    created_at = serializers.DateTimeField(source='post.created_at', read_only=True)

    class Meta:
        model = GroupPost
        fields = [
            'id', 'post_id', 'group', 'user', 'author', 'caption', 'media', 'like_count',
            'comment_count', 'is_approved', 'is_anonymous', 'is_owner', 'created_at'
        ]
        read_only_fields = ['id', 'post_id', 'group', 'author', 'is_approved', 'is_owner', 'created_at']

    def get_is_owner(self, instance) -> bool:
        request = self.context.get('request')
        if not request or not getattr(request, 'user', None) or not request.user.is_authenticated:
            return False
        post = getattr(instance, 'post', None)
        if not post:
            return False
        return post.user_id == request.user.id

    def get_author(self, instance):
        post = getattr(instance, 'post', None)
        user = getattr(post, 'user', None) if post else None
        return get_author_representation(
            user=user,
            group=getattr(instance, 'group', None),
            is_anonymous=instance.is_anonymous
        )

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if instance.is_anonymous:
            ret['user'] = None
        return ret


class GroupReportSerializer(serializers.ModelSerializer):
    reporter = SimpleUserSerializer(read_only=True)
    reported_user_info = SimpleUserSerializer(source='reported_user', read_only=True)

    class Meta:
        model = GroupReport
        fields = [
            'id', 'group', 'reporter', 'reported_user', 'reported_user_info',
            'reason', 'details', 'status', 'resolution_message', 'created_at', 'resolved_at'
        ]
        read_only_fields = ['id', 'group', 'reporter', 'status', 'resolution_message', 'created_at', 'resolved_at']


class GroupInviteSerializer(serializers.ModelSerializer):
    group = SimpleGroupSerializer(read_only=True)
    sender = SimpleUserSerializer(read_only=True)
    receiver = SimpleUserSerializer(read_only=True)

    class Meta:
        model = GroupInvite
        fields = ['id', 'group', 'sender', 'receiver', 'status', 'created_at']
        read_only_fields = ['id', 'status', 'created_at']


class AddGroupAdminSerializer(serializers.Serializer):
    user_id = serializers.UUIDField(required=True)


class GroupJoinRequestSerializer(serializers.ModelSerializer):
    group = SimpleGroupSerializer(read_only=True)
    user = SimpleUserSerializer(read_only=True)
    responded_by = SimpleUserSerializer(read_only=True)

    class Meta:
        model = GroupJoinRequest
        fields = ['id', 'group', 'user', 'status', 'created_at', 'responded_at', 'responded_by']
        read_only_fields = ['id', 'group', 'user', 'status', 'created_at', 'responded_at', 'responded_by']


