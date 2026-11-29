from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Group, GroupMembership, GroupPost, GroupReport, GroupInvite, GroupJoinRequest

@admin.register(Group)
class GroupAdmin(ModelAdmin):
    list_display = ('id', 'owner', 'name', 'privacy', 'post_approval', 'member_count', 'created_at')
    list_filter = ('privacy', 'post_approval', 'created_at')
    search_fields = ('name', 'owner__email')

@admin.register(GroupMembership)
class GroupMembershipAdmin(ModelAdmin):
    list_display = ('id', 'group', 'user', 'role', 'joined_at')
    list_filter = ('role', 'joined_at')
    search_fields = ('group__name', 'user__email')

@admin.register(GroupPost)
class GroupPostAdmin(ModelAdmin):
    list_display = ('id', 'post', 'group', 'is_approved')
    list_filter = ('is_approved',)
    search_fields = ('group__name', 'post__caption')

@admin.register(GroupReport)
class GroupReportAdmin(ModelAdmin):
    list_display = ('id', 'reporter', 'group', 'reason', 'status', 'created_at')
    list_filter = ('status', 'reason', 'created_at')
    search_fields = ('group__name', 'reporter__email')

@admin.register(GroupInvite)
class GroupInviteAdmin(ModelAdmin):
    list_display = ('id', 'group', 'sender', 'receiver', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('group__name', 'sender__email', 'receiver__email')

@admin.register(GroupJoinRequest)
class GroupJoinRequestAdmin(ModelAdmin):
    list_display = ('id', 'group', 'user', 'status', 'created_at', 'responded_at', 'responded_by')
    list_filter = ('status', 'created_at')
    search_fields = ('group__name', 'user__email')


