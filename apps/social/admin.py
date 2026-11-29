from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Post, PostMedia, Story, Like, Comment

@admin.register(Post)
class PostAdmin(ModelAdmin):
    list_display = ('id', 'user', 'visibility', 'comment_enabled', 'like_count', 'comment_count', 'created_at')
    list_filter = ('visibility', 'comment_enabled', 'created_at')
    search_fields = ('user__email', 'caption')

@admin.register(PostMedia)
class PostMediaAdmin(ModelAdmin):
    list_display = ('id', 'post', 'file', 'media_type', 'sort_order')
    list_filter = ('media_type',)
    search_fields = ('post__id',)

@admin.register(Story)
class StoryAdmin(ModelAdmin):
    list_display = ('id', 'user', 'media_type', 'expires_at', 'view_count', 'created_at')
    list_filter = ('media_type', 'created_at')
    search_fields = ('user__email',)

@admin.register(Like)
class LikeAdmin(ModelAdmin):
    list_display = ('id', 'user', 'post', 'created_at')
    search_fields = ('user__email', 'post__id')

@admin.register(Comment)
class CommentAdmin(ModelAdmin):
    list_display = ('id', 'post', 'user', 'parent', 'created_at')
    search_fields = ('post__id', 'user__email', 'content')

