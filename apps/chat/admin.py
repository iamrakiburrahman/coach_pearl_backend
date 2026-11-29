from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Conversation, ConversationParticipant, ConversationMessage, Call

@admin.register(Conversation)
class ConversationAdmin(ModelAdmin):
    list_display = ('id', 'type', 'created_by', 'created_at')
    list_filter = ('type', 'created_at')
    search_fields = ('id', 'created_by__email')

@admin.register(ConversationParticipant)
class ConversationParticipantAdmin(ModelAdmin):
    list_display = ('id', 'conversation', 'user')
    search_fields = ('conversation__id', 'user__email')

@admin.register(ConversationMessage)
class ConversationMessageAdmin(ModelAdmin):
    list_display = ('id', 'conversation', 'sender', 'message_type', 'is_seen', 'created_at')
    list_filter = ('message_type', 'is_seen', 'created_at')
    search_fields = ('conversation__id', 'sender__email', 'message')

@admin.register(Call)
class CallAdmin(ModelAdmin):
    list_display = ('id', 'conversation', 'caller', 'receiver', 'type', 'status', 'started_at', 'ended_at')
    list_filter = ('type', 'status', 'started_at')
    search_fields = ('conversation__id', 'caller__email', 'receiver__email')

