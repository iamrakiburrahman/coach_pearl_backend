from typing import Any
from rest_framework import generics, permissions, renderers, status
from rest_framework.views import APIView
from rest_framework.request import Request
from rest_framework.response import Response
from .models import Report, Policy
from .serializers import (
    ReportSerializer,
    PolicySerializer,
    AppNotificationSerializer,
    AppNotificationBulkReadSerializer,
    AppNotificationBulkDeleteSerializer
)
from .services.policy import get_policy_by_type, get_all_policies
from .services.notification_service import (
    get_user_notifications_queryset,
    get_user_unread_notification_count,
    get_user_notification_detail,
    mark_notification_as_read,
    mark_user_notifications_as_read_bulk,
    delete_user_notification,
    delete_user_notifications_bulk
)
from apps.user.paginations import DefaultPagination
from .services.app_verification import (
    build_deep_link_fallback_html,
    get_android_assetlinks,
    get_ios_apple_app_site_association,
)

class ReportCreateView(generics.CreateAPIView):
    """
    POST /api/v1/main/reports/ - Report a user to admin.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ReportSerializer


class PolicyListView(generics.ListAPIView):
    """
    GET /api/v1/main/policies/ - List all policies.
    Public response.
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = PolicySerializer

    def get_queryset(self):
        return get_all_policies()


class PolicyDetailView(generics.GenericAPIView):
    """
    GET /api/v1/main/policies/<str:policy_type>/ - Get specific policy.
    Public response.
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = PolicySerializer

    def get(self, request, policy_type):
        policy_type_upper = policy_type.upper()
        if policy_type_upper not in Policy.PolicyType.values:
            return Response(
                {"error": f"Invalid policy type. Supported types are: {', '.join(Policy.PolicyType.values)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        policy = get_policy_by_type(policy_type_upper)
        if not policy:
            return Response(
                {"error": "Policy not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        
        serializer = self.get_serializer(policy)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AssetLinksView(APIView):
    """
    GET /.well-known/assetlinks.json
    Android Digital Asset Links verification statement list.
    Public response.
    """
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    renderer_classes = [renderers.JSONRenderer]

    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        data = get_android_assetlinks()
        return Response(data, status=status.HTTP_200_OK)


class AppleAppSiteAssociationView(APIView):
    """
    GET /.well-known/apple-app-site-association
    GET /apple-app-site-association
    Apple App Site Association (AASA) for iOS Universal Links.
    Public response.
    """
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    renderer_classes = [renderers.JSONRenderer]

    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        data = get_ios_apple_app_site_association()
        return Response(data, status=status.HTTP_200_OK)


class DeepLinkFallbackView(APIView):
    """
    GET /posts/<item_id>, /groups/<item_id>, /group-posts/<item_id>,
        /coaches/<item_id>, /users/<item_id>
    Browser fallback page that redirects into the Pearl mobile app via custom scheme.
    """
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request: Request, entity_type: str, item_id: str, *args: Any, **kwargs: Any):
        from django.http import HttpResponse
        html = build_deep_link_fallback_html(entity_type=entity_type, item_id=item_id)
        return HttpResponse(html, content_type="text/html; charset=utf-8", status=status.HTTP_200_OK)


class UserNotificationListView(generics.ListAPIView):
    """
    GET /api/v1/main/notifications/
    GET /api/v1/user/notifications/
    GET /api/v1/coaches/notifications/
    List notifications for the authenticated user or coach.
    Supports query parameters:
    - is_read: (bool) true or false
    - type: (str) filter by notification type (e.g. PUSH, ADMIN_MESSAGE, SESSION)
    - search: (str) search in title or body
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AppNotificationSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        is_read_param = self.request.query_params.get('is_read')
        is_read = None
        if is_read_param is not None:
            if str(is_read_param).lower() in ['true', '1']:
                is_read = True
            elif str(is_read_param).lower() in ['false', '0']:
                is_read = False

        notif_type = self.request.query_params.get('type')
        search_query = self.request.query_params.get('search')

        return get_user_notifications_queryset(
            user=self.request.user,
            is_read=is_read,
            notif_type=notif_type,
            search_query=search_query
        )


class UserNotificationUnreadCountView(APIView):
    """
    GET /api/v1/main/notifications/unread-count/
    GET /api/v1/user/notifications/unread-count/
    GET /api/v1/coaches/notifications/unread-count/
    Get the unread notification count for badge counts in client applications.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        count = get_user_unread_notification_count(request.user)
        return Response({"unread_count": count}, status=status.HTTP_200_OK)


class UserNotificationDetailView(generics.RetrieveDestroyAPIView):
    """
    GET    /api/v1/main/notifications/<uuid:pk>/ - Retrieve notification detail.
    DELETE /api/v1/main/notifications/<uuid:pk>/ - Delete a specific notification.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AppNotificationSerializer

    def get_object(self):
        return get_user_notification_detail(self.request.user, self.kwargs.get('pk'))

    def delete(self, request, *args, **kwargs):
        delete_user_notification(request.user, self.kwargs.get('pk'))
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserNotificationMarkReadView(APIView):
    """
    PATCH /api/v1/main/notifications/<uuid:pk>/read/
    POST  /api/v1/main/notifications/<uuid:pk>/read/
    Mark a single notification as read.
    """
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        notif = mark_notification_as_read(request.user, pk)
        serializer = AppNotificationSerializer(notif, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request, pk):
        return self.patch(request, pk)


class UserNotificationBulkMarkReadView(APIView):
    """
    POST /api/v1/main/notifications/mark-read/
    Mark multiple notifications as read.
    Body:
    - mark_all: boolean (optional) - mark all unread notifications as read.
    - notification_ids: list of UUIDs (optional) - mark specified IDs as read.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = AppNotificationBulkReadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        mark_all = serializer.validated_data.get('mark_all', False)
        notification_ids = serializer.validated_data.get('notification_ids', [])

        updated_count = mark_user_notifications_as_read_bulk(
            user=request.user,
            notification_ids=notification_ids,
            mark_all=mark_all
        )
        remaining_unread = get_user_unread_notification_count(request.user)

        return Response({
            "message": f"{updated_count} notification(s) marked as read.",
            "marked_read_count": updated_count,
            "unread_count": remaining_unread
        }, status=status.HTTP_200_OK)


class UserNotificationBulkDeleteView(APIView):
    """
    POST /api/v1/main/notifications/bulk-delete/
    Delete multiple notifications.
    Body:
    - notification_ids: list of UUIDs (required)
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = AppNotificationBulkDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        notification_ids = serializer.validated_data['notification_ids']
        deleted_count = delete_user_notifications_bulk(
            user=request.user,
            notification_ids=notification_ids
        )

        return Response({
            "message": f"{deleted_count} notification(s) deleted.",
            "deleted_count": deleted_count
        }, status=status.HTTP_200_OK)
