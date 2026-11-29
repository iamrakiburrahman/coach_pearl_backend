from rest_framework import serializers
from apps.friends.models import Friendship
from apps.accounts.models import User
from apps.accounts.utils import AbsoluteAvatarField

class FriendSuggestionSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='profile.full_name', read_only=True)
    avatar = AbsoluteAvatarField(source='profile.avatar', read_only=True)

    class Meta:
        model = User
        fields = ['id', 'email', 'full_name', 'avatar']

class FriendshipSerializer(serializers.ModelSerializer):
    status = serializers.CharField(read_only=True)
    friend_user = serializers.SerializerMethodField()
    class Meta:
        model = Friendship
        fields = ['id', 'receiver', 'friend_user', 'status', 'created_at', 'accepted_at']

    def get_friend_user(self, obj):
        """
        Get the user ID of the friend in the friendship.
        """
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            user = request.user
            if obj.sender == user:
                return FriendSuggestionSerializer(obj.receiver, context=self.context).data
            elif obj.receiver == user:
                return FriendSuggestionSerializer(obj.sender, context=self.context).data
        return None


