from django.urls import path
from . import views

urlpatterns = [
    path('posts/', views.PostListCreateView.as_view(), name='post-list-create'),
    path('posts/<uuid:pk>/', views.PostRetrieveUpdateDestroyView.as_view(), name='post-detail'),
    path('posts/<uuid:pk>/like/', views.PostLikeView.as_view(), name='post-like'),
    path('posts/<uuid:pk>/comment/', views.PostCommentView.as_view(), name='post-comment'),
    path('comments/<uuid:pk>/', views.CommentRetrieveDestroyView.as_view(), name='comment-detail'),
    path('comments/<uuid:pk>/reply/', views.CommentReplyView.as_view(), name='comment-reply'),
    path('stories/', views.StoryListCreateView.as_view(), name='story-list-create'),
    path('stories/friends/', views.FriendStoryListView.as_view(), name='story-friends-list'),
    path('stories/<uuid:pk>/', views.StoryRetrieveDestroyView.as_view(), name='story-detail'),
    # path('likes/', views.LikeListCreateView.as_view(), name='like-list-create'),
    # path('likes/<uuid:pk>/', views.LikeRetrieveUpdateDestroyView.as_view(), name='like-detail'),
]
