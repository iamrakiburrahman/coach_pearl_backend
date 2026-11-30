from rest_framework import serializers
from .models import Report, Policy, SiteSetting, Notification, NotificationAttachment
from apps.accounts.models import User

class ReportSerializer(serializers.ModelSerializer):
    reported_user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source='reported_user',
        required=False,
        allow_null=True,
        write_only=True
    )
    reported_user = serializers.SerializerMethodField(read_only=True)
    target_source = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    target_id = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = Report
        fields = [
            'id',
            'reported_user_id',
            'reported_user',
            'target_source',
            'target_id',
            'reason',
            'details',
            'status',
            'created_at'
        ]
        read_only_fields = ['id', 'status', 'created_at']

    def get_reported_user(self, obj):
        if not obj.reported_user:
            return None
        return {
            "id": obj.reported_user.id,
            "email": obj.reported_user.email
        }

    def validate(self, data):
        request = self.context.get('request')
        if not request or not request.user:
            raise serializers.ValidationError("Authentication required.")

        target_source = data.get('target_source')
        if not target_source and 'target_type' in self.initial_data:
            target_source = self.initial_data.get('target_type')

        if target_source:
            target_source = str(target_source).strip().upper()
            data['target_source'] = target_source

        target_id = data.get('target_id')
        reported_user = data.get('reported_user')

        # Auto-resolve reported_user from target_id if not provided
        if not reported_user and target_id:
            if target_source in ['USER', 'COACH']:
                target_user = User.objects.filter(id=target_id).first()
                if target_user:
                    data['reported_user'] = target_user
                    reported_user = target_user
            elif target_source == 'POST':
                from apps.social.models import Post
                post = Post.objects.filter(id=target_id).select_related('user').first()
                if post is not None and getattr(post, 'user', None) is not None:
                    data['reported_user'] = post.user
                    reported_user = post.user
            elif target_source == 'COMMENT':
                from apps.social.models import Comment
                comment = Comment.objects.filter(id=target_id).select_related('user').first()
                if comment is not None and getattr(comment, 'user', None) is not None:
                    data['reported_user'] = comment.user
                    reported_user = comment.user

        # If target_source and target_id are not provided, default to reporting user as initially
        if not target_source and not target_id:
            if not reported_user:
                raise serializers.ValidationError({"reported_user_id": "This field is required."})
            data['target_source'] = Report.TargetSource.USER
            data['target_id'] = str(reported_user.id)
        elif not target_source and reported_user:
            data['target_source'] = Report.TargetSource.USER
        elif not target_id and reported_user:
            data['target_id'] = str(reported_user.id)

        if not reported_user and not (target_source and target_id):
            raise serializers.ValidationError("Either a reported user or target source and ID must be provided.")

        if reported_user == request.user:
            raise serializers.ValidationError("You cannot report yourself.")

        if target_source in ['USER', 'COACH'] and target_id and str(target_id) == str(request.user.id):
            raise serializers.ValidationError("You cannot report yourself.")

        return data

    def create(self, validated_data):
        request = self.context.get('request')
        if request and getattr(request, 'user', None):
            validated_data['reporter'] = request.user
        report = super().create(validated_data)

        try:
            from apps.dashboard.services.admin_notification_service import create_admin_notification
            from apps.main.models import AdminNotification
            target_name = (
                f"{report.target_source}:{report.target_id}"
                if report.target_source and report.target_id
                else (report.reported_user.email if report.reported_user else "N/A")
            )
            create_admin_notification(
                title=f"New Report: {report.reason}",
                message=f"User {report.reporter.email} submitted a report against {target_name} for '{report.reason}'.",
                notification_type=AdminNotification.NotificationType.REPORT,
                target_id=str(report.id),
                metadata={
                    "reporter_id": str(report.reporter.id),
                    "reported_user_id": str(report.reported_user.id) if report.reported_user else None,
                    "target_source": report.target_source,
                    "target_id": str(report.target_id) if report.target_id else None,
                    "reason": report.reason
                }
            )
        except Exception:
            pass

        return report



class PolicySerializer(serializers.ModelSerializer):
    support_email = serializers.SerializerMethodField()

    class Meta:
        model = Policy
        fields = ['id', 'type', 'content', 'support_email', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_support_email(self, obj) -> str:
        return SiteSetting.get_settings().support_email or 'support@strongby2.com'


class SiteSettingSerializer(serializers.ModelSerializer):
    """
    Serializer for the SiteSetting model exposing session, call, text commissions, and support email.
    """
    session_commission = serializers.DecimalField(
        source='session_commision',
        max_digits=5,
        decimal_places=2,
        required=False
    )

    class Meta:
        model = SiteSetting
        fields = [
            'id',
            'session_commision',
            'session_commission',
            'call_commission_percentage',
            'text_commission_percentage',
            'support_email',
            'updated_at'
        ]


class NotificationAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationAttachment
        fields = ['id', 'file', 'created_at']


class AppNotificationSerializer(serializers.ModelSerializer):
    message = serializers.CharField(source='body', read_only=True)
    attachments = NotificationAttachmentSerializer(many=True, read_only=True)
    poster = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            'id',
            'title',
            'body',
            'message',
            'poster',
            'type',
            'is_read',
            'attachments',
            'created_at'
        ]

    def get_poster(self, obj):
        if obj.poster:
            request = self.context.get('request')
            if request and hasattr(obj.poster, 'url'):
                try:
                    return request.build_absolute_uri(obj.poster.url)
                except Exception:
                    pass
            return getattr(obj.poster, 'url', str(obj.poster))
        return None


class AppNotificationBulkReadSerializer(serializers.Serializer):
    notification_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list
    )
    mark_all = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if not attrs.get('mark_all') and not attrs.get('notification_ids'):
            raise serializers.ValidationError("Either 'mark_all' must be true or 'notification_ids' must be provided.")
        return attrs


class AppNotificationBulkDeleteSerializer(serializers.Serializer):
    notification_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=True,
        allow_empty=False
    )



