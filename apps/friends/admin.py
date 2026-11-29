from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Friendship

@admin.register(Friendship)
class FriendshipAdmin(ModelAdmin):
    list_display = ('id', 'sender', 'receiver', 'status', 'created_at', 'accepted_at')
    list_filter = ('status', 'created_at')
    search_fields = ('sender__email', 'receiver__email')

