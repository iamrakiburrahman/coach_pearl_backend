from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework import status
from .models import Post, Like, Comment, Story, PostMedia
from .serializers import PostSerializer, CommentSerializer, StorySerializer
from apps.user.paginations import DefaultPagination
from .services.posts import (
    get_my_posts, get_friend_posts, get_global_posts, get_post_by_id,
    toggle_post_like, get_post_comments, create_post_comment,
    get_comment_replies, create_comment_reply,
    get_comment_by_id, delete_comment, delete_post
)
from .services.stories import (
    get_my_stories, get_friend_stories, get_story_by_id
)
from .services.file_type import is_supported_file_type
from django.utils import timezone
from datetime import timedelta
from django.db import transaction
from rest_framework.generics import (
    ListAPIView,
    ListCreateAPIView, 
    RetrieveUpdateDestroyAPIView,
    GenericAPIView,
    RetrieveDestroyAPIView
)

class PostListCreateView(ListCreateAPIView):
    serializer_class = PostSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = DefaultPagination

    def get_queryset(self):
        user = self.request.user
        mypost = self.request.query_params.get('is_self', 'false').lower() == 'true'
        friend_posts = self.request.query_params.get('is_friend', 'false').lower() == 'true'

        if mypost:
            return get_my_posts(user)

        elif friend_posts:
            return get_friend_posts(user)

        else:
            return get_global_posts(user)

    def perform_create(self, serializer):
        media_data = self.request.FILES.getlist('media')
        with transaction.atomic():
            instance = serializer.save(user=self.request.user)
            for media in media_data:
                file_name = media.name
                if not is_supported_file_type(file_name): 
                    raise ValidationError({"error": "File not supported."})
                instance.media.create(
                    file=media
                )

class PostRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    serializer_class = PostSerializer
    permission_classes = [IsAuthenticated]
    
    def get_object(self):
        pk = self.kwargs.get('pk')
        post = get_post_by_id(pk, user=self.request.user)
        if self.request.method in ('PUT', 'PATCH') and post.user != self.request.user:
            raise PermissionDenied("You do not have permission to modify this post.")
        return post

    def perform_destroy(self, instance):
        delete_post(instance, user=self.request.user)

    def get_queryset(self):
        return Post.objects.all()
    
class PostLikeView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PostSerializer

    def post(self, request, *args, **kwargs):
        post_id = self.kwargs.get('pk')
        is_liked, post = toggle_post_like(user=request.user, post_id=post_id)
        if is_liked:
            return Response({'message': 'Post liked.'}, status=status.HTTP_200_OK)
        else:
            return Response({'message': 'Post unliked.'}, status=status.HTTP_200_OK)

class PostCommentView(ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CommentSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        post_id = self.kwargs.get('pk')
        return get_post_comments(post_id=post_id, user=self.request.user)

    def perform_create(self, serializer):
        post_id = self.kwargs.get('pk')
        content = serializer.validated_data.get('content')
        parent = serializer.validated_data.get('parent')
        parent_id = parent.id if parent else None
        is_anonymous = serializer.validated_data.get('is_anonymous')
        if is_anonymous is None:
            raw_anon = self.request.data.get('is_anonymous')
            if raw_anon is not None:
                is_anonymous = str(raw_anon).lower() in ('true', '1', 't')
            else:
                is_anonymous = False

        comment = create_post_comment(
            user=self.request.user,
            post_id=post_id,
            content=content,
            parent_id=parent_id,
            is_anonymous=is_anonymous
        )
        serializer.instance = comment

class CommentReplyView(ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CommentSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        parent_id = self.kwargs.get('pk')
        return get_comment_replies(parent_id=parent_id, user=self.request.user)

    def perform_create(self, serializer):
        parent_id = self.kwargs.get('pk')
        content = serializer.validated_data.get('content')
        is_anonymous = serializer.validated_data.get('is_anonymous')
        if is_anonymous is None:
            raw_anon = self.request.data.get('is_anonymous')
            if raw_anon is not None:
                is_anonymous = str(raw_anon).lower() in ('true', '1', 't')
            else:
                is_anonymous = False

        reply = create_comment_reply(
            user=self.request.user,
            parent_id=parent_id,
            content=content,
            is_anonymous=is_anonymous
        )
        serializer.instance = reply

class CommentRetrieveDestroyView(RetrieveDestroyAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CommentSerializer
    queryset = Comment.objects.all()

    def get_object(self):
        pk = self.kwargs.get('pk')
        return get_comment_by_id(pk, user=self.request.user)

    def perform_destroy(self, instance):
        delete_comment(instance, user=self.request.user)

class StoryListCreateView(ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = StorySerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        return get_my_stories(self.request.user)

    def perform_create(self, serializer):
        expires_at = timezone.now() + timedelta(hours=24)  # Stories expire after 24 hours
        serializer.save(user=self.request.user, expires_at=expires_at)


class FriendStoryListView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = StorySerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        include_expired = self.request.query_params.get('include_expired', 'false').lower() == 'true'
        return get_friend_stories(user=self.request.user, include_expired=include_expired)


class StoryRetrieveDestroyView(RetrieveDestroyAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = StorySerializer
    queryset = Story.objects.all()

    def get_object(self):
        pk = self.kwargs.get('pk')
        story = get_story_by_id(pk, user=self.request.user)
        if self.request.method not in ('GET', 'HEAD', 'OPTIONS') and story.user != self.request.user:
            raise PermissionDenied("You do not have permission to delete this story.")
        return story

    def get_queryset(self):
        return get_my_stories(self.request.user)

