from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import DailyWisdom, Notification, Report, SiteSetting, AppVerification, AdminNotification

@admin.register(DailyWisdom)
class DailyWisdomAdmin(ModelAdmin):
    list_display = ('id', 'user', 'content', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('user__email', 'content')

@admin.register(AdminNotification)
class AdminNotificationAdmin(ModelAdmin):
    list_display = ('id', 'title', 'notification_type', 'recipient', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read', 'created_at')
    search_fields = ('title', 'message', 'target_id')
    readonly_fields = ('created_at', 'updated_at', 'read_at')

@admin.register(Notification)
class NotificationAdmin(ModelAdmin):
    list_display = ('id', 'user', 'title', 'type', 'is_read', 'created_at')
    list_filter = ('type', 'is_read', 'created_at')
    search_fields = ('user__email', 'title')

@admin.register(Report)
class ReportAdmin(ModelAdmin):
    list_display = ('id', 'reporter', 'reported_user', 'target_source', 'target_id', 'reason', 'status', 'created_at')
    list_filter = ('target_source', 'status', 'reason', 'created_at')
    search_fields = ('reporter__email', 'reported_user__email', 'target_source', 'target_id', 'reason')

# The site settings admin don't need to show the list view. the site settings are a singleton model, so we can just redirect to the change view of the first instance.
@admin.register(SiteSetting)
class SiteSettingAdmin(ModelAdmin):
    list_display = ('id', 'updated_at')

    def changelist_view(self, request, extra_context=None):
        # Redirect to the change view of the first instance
        first_instance = SiteSetting.objects.first()
        if first_instance:
            return self.change_view(request, str(first_instance.id))
        else:
            return super().changelist_view(request, extra_context)


@admin.register(AppVerification)
class AppVerificationAdmin(ModelAdmin):
    list_display = ('platform', 'name', 'package_name', 'team_id', 'is_active', 'updated_at')
    list_filter = ('platform', 'is_active')
    search_fields = ('name', 'package_name', 'fingerprints', 'team_id')
    fieldsets = (
        ("Platform & Identification", {
            "fields": ("platform", "name", "is_active")
        }),
        ("Android Settings (assetlinks.json)", {
            "fields": ("package_name", "fingerprints", "relation"),
            "description": "Configures /.well-known/assetlinks.json for Android App Links."
        }),
        ("iOS Settings (apple-app-site-association)", {
            "fields": ("team_id", "paths"),
            "description": "Configures /.well-known/apple-app-site-association for iOS Universal Links. Uses package_name above as the Bundle ID."
        }),
        ("Raw JSON Override (Optional)", {
            "fields": ("raw_json",),
            "description": "Optional: If provided, this custom JSON payload is directly returned instead of auto-generating from the fields above."
        }),
    )
