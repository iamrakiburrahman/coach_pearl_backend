from django.shortcuts import get_object_or_404
from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView, GenericAPIView, ListCreateAPIView, DestroyAPIView, RetrieveAPIView
from rest_framework_simplejwt.views import TokenObtainPairView
from apps.dashboard.permissions import IsAdminUser
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from apps.dashboard.serializers import (
    DashboardUserSerializer,
    UserStatusUpdateSerializer,
    UserManagementStatsSerializer,
    AdminTokenObtainPairSerializer,
    UserDetailOverviewSerializer,
    UserSessionSerializer,
    UserPaymentSerializer,
    DashboardCoachSerializer,
    DashboardCoachPerformanceSerializer,
    CoachStatusUpdateSerializer,
    CoachManagementStatsSerializer,
    DashboardCoachDetailSerializer,
    CoachRejectSerializer,
    PolicyUpdateSerializer,
    DashboardSettingsSerializer,
    DashboardSettingsUpdateSerializer,
    NotificationSettingSerializer,
    PushNotificationCreateSerializer,
    PushNotificationSerializer,
    MarketAnalyticsStatsSerializer,
    MarketAnalyticsUserSerializer,
    MarketAnalyticsCoachSerializer,
    UserCoachGrowthQuerySerializer,
    RevenueTrendQuerySerializer,
    DashboardAnalyticsStatsResponseSerializer,
    DashboardReportSerializer,
    DashboardReportResolveSerializer,
    DashboardReportModerateSerializer,
    DashboardPayoutRequestSerializer,
    DashboardPayoutDetailSerializer,
    DashboardPayoutRejectSerializer,
    DashboardWalletTransactionSerializer,
    DashboardPaymentSerializer,
    DashboardPaymentStatusUpdateSerializer,
    BiddingSessionListSerializer,
    BiddingSessionDetailSerializer,
    BiddingSessionCreateSerializer,
    BiddingSessionUpdateSerializer,
    BiddingSlotSerializer,
    BiddingAutomationConfigSerializer,
    BiddingSystemToggleSerializer,
    DashboardOverviewResponseSerializer,
    DashboardFinancialStatsSerializer,
    FinancialChartQuerySerializer,
    FinancialChartResponseSerializer,
    DashboardSendMessageSerializer,
    DashboardSendMessageResponseSerializer,
    AdminNotificationSerializer,
    AdminNotificationBulkMarkReadSerializer,
    AdminNotificationBulkDeleteSerializer,
    DashboardDiscountListSerializer,
    DashboardDiscountCreateUpdateSerializer,
    DashboardCreditPackSerializer,
)
from apps.coaches.models import CreditPack
from apps.finance.models import Discount
from apps.dashboard.services.admin_notification_service import (
    get_admin_notifications_queryset,
    get_admin_notification_counts,
    get_admin_notification_by_id,
    mark_admin_notification_as_read,
    mark_admin_notifications_as_read_bulk,
    delete_admin_notification,
    delete_admin_notifications_bulk,
)
from apps.dashboard.services.overview import get_dashboard_overview_data
from apps.dashboard.services.bidding_management import (
    create_bidding_session,
    list_dashboard_bidding_sessions,
    get_dashboard_bidding_session_detail,
    get_active_dashboard_bidding_session,
    get_bidding_automation_status,
    update_bidding_automation_config,
    toggle_bidding_system,
    list_bidders_for_slot,
    list_lottery_tickets_for_session,
    finalize_bidding_session,
    update_bidding_session
)
from apps.dashboard.services.payment_management import (
    list_dashboard_payments,
    get_dashboard_payment_summary_stats,
    update_payment_status,
    get_financial_stats
)
from apps.dashboard.services.transaction_management import (
    list_dashboard_transactions,
    get_dashboard_transaction_summary_stats
)
from apps.dashboard.services.payout_management import (
    get_payout_summary_stats,
    list_dashboard_payout_requests,
    get_dashboard_payout_detail,
    approve_payout_request,
    reject_payout_request
)
from apps.dashboard.services.report_management import (
    get_reports_list_data,
    get_report_by_id,
    resolve_report,
    get_report_counts,
    moderate_report,
)
from apps.dashboard.services.market_analytics import (
    get_market_analytics_stats,
    get_market_analytics_user_data,
    get_market_analytics_coach_data,
    get_user_coach_growth_data,
    get_revenue_trend_data,
    get_analytics_performance_stats
)
from apps.dashboard.services.financial_charts import get_financial_chart_data
from apps.dashboard.services.site_settings import (
    get_dashboard_settings_data,
    update_site_session_commission
)
from apps.dashboard.services.notification_management import (
    get_notification_settings_data,
    update_notification_settings_data,
    create_push_notification_entry,
    get_push_notifications_queryset
)
from apps.dashboard.services.user_management import (
    get_user_list_data,
    update_user_status,
    get_user_management_stats,
    get_user_details_overview,
    get_user_completed_sessions_queryset,
    get_user_upcoming_sessions_queryset,
    get_user_payments_queryset
)
from apps.dashboard.services.coach_management import (
    get_coach_list_data,
    get_coach_performance_list_data,
    update_coach_status,
    get_coach_management_stats,
    get_coach_detail,
    reject_coach,
    approve_coach
)
from apps.dashboard.services.policy_management import (
    create_or_update_policy,
    get_policy_by_type,
    get_all_policies
)
from apps.main.models import Policy
from apps.main.serializers import PolicySerializer
from apps.user.paginations import DefaultPagination
from apps.coaches.models import CoachingStyleOption, ExpertiseArea, ExpertiseLevel
from apps.coaches.serializers import CoachingStyleOptionSerializer, ExpertiseAreaSerializer, ExpertiseLevelSerializer
from apps.finance.serializers import PlanSerializer
from apps.finance.enums import ALLOWED_PLAN_FEATURES, FEATURE_CONFIG
from apps.finance.services.plan_management import (
    validate_plan_type,
    list_plans_by_type,
    create_plan,
    update_plan,
    delete_plan
)

class AdminLoginView(TokenObtainPairView):
    """
    Endpoint for dashboard admin login. Only allows accounts with admin role, is_staff, or is_superuser.
    """
    serializer_class = AdminTokenObtainPairSerializer


class DashboardUserListView(ListAPIView):
    """
    API endpoint to list users with role='user'.
    Supports pagination, search by name/email, and filtering by profile status (active, flagged, blocked).
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardUserSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        search_query = self.request.query_params.get('search', None)
        status_filter = self.request.query_params.get('status', None)
        return get_user_list_data(search_query=search_query, status_filter=status_filter)

class DashboardUserStatusUpdateView(GenericAPIView):
    """
    API endpoint to update the profile status of a user.
    """
    permission_classes = [IsAdminUser]
    serializer_class = UserStatusUpdateSerializer

    def patch(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            new_status = serializer.validated_data.get('status')
            source = request.query_params.get('source')
            profile = update_user_status(user_id=pk, new_status=new_status, source=source)
            return Response({
                "message": "User status updated successfully.",
                "status": profile.status.capitalize()
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class DashboardStatsView(GenericAPIView):
    """
    API endpoint to retrieve user management stats: total users, active today, flagged, and blocked.
    """
    permission_classes = [IsAdminUser]
    serializer_class = UserManagementStatsSerializer

    def get(self, request):
        stats_data = get_user_management_stats()
        serializer = self.get_serializer(stats_data)
        return Response(serializer.data, status=status.HTTP_200_OK)

class DashboardUserDetailOverviewView(GenericAPIView):
    """
    API endpoint to retrieve user details overview (KPI cards + Activity Overview metrics).
    """
    permission_classes = [IsAdminUser]
    serializer_class = UserDetailOverviewSerializer

    def get(self, request, pk):
        overview_data = get_user_details_overview(user_id=pk)
        serializer = self.get_serializer(overview_data)
        return Response(serializer.data, status=status.HTTP_200_OK)

class DashboardUserCompletedSessionsListView(ListAPIView):
    """
    API endpoint to retrieve paginated completed sessions list for a user.
    """
    permission_classes = [IsAdminUser]
    serializer_class = UserSessionSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        return get_user_completed_sessions_queryset(user_id=self.kwargs['pk'])

class DashboardUserUpcomingSessionsListView(ListAPIView):
    """
    API endpoint to retrieve paginated upcoming sessions list for a user.
    """
    permission_classes = [IsAdminUser]
    serializer_class = UserSessionSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        return get_user_upcoming_sessions_queryset(user_id=self.kwargs['pk'])

class DashboardUserPaymentsListView(ListAPIView):
    """
    API endpoint to retrieve paginated payment history list for a user.
    """
    permission_classes = [IsAdminUser]
    serializer_class = UserPaymentSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        return get_user_payments_queryset(user_id=self.kwargs['pk'])


class DashboardCoachListView(ListAPIView):
    """
    API endpoint to list coaches with filter, pagination and search.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardCoachSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        search_query = self.request.query_params.get('search', None)
        status_filter = self.request.query_params.get('status', None)
        return get_coach_list_data(search_query=search_query, status_filter=status_filter)


class DashboardCoachPerformanceListView(ListAPIView):
    """
    API endpoint to list coach performance metrics for dashboard with pagination.
    Supports search, plan filter, and ordering.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardCoachPerformanceSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        search_query = self.request.query_params.get('search', None)
        plan_filter = self.request.query_params.get('plan', None)
        ordering = self.request.query_params.get('ordering', None)
        return get_coach_performance_list_data(
            search_query=search_query,
            plan_filter=plan_filter,
            ordering=ordering
        )


class DashboardCoachStatsView(GenericAPIView):
    """
    API endpoint to retrieve coach management stats.
    """
    permission_classes = [IsAdminUser]
    serializer_class = CoachManagementStatsSerializer

    def get(self, request):
        stats_data = get_coach_management_stats()
        serializer = self.get_serializer(stats_data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardCoachStatusUpdateView(GenericAPIView):
    """
    API endpoint to update the status of a coach profile.
    """
    permission_classes = [IsAdminUser]
    serializer_class = CoachStatusUpdateSerializer

    def patch(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            new_status = serializer.validated_data.get('status')
            source = request.query_params.get('source')
            profile = update_coach_status(coach_profile_id=pk, new_status=new_status, source=source)
            return Response({
                "message": "Coach status updated successfully.",
                "status": profile.status.capitalize()
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DashboardCoachingStyleListView(ListCreateAPIView):
    """
    GET /api/v1/dashboard/coaching-styles/ - List all coaching styles.
    POST /api/v1/dashboard/coaching-styles/ - Create a new coaching style.
    """
    permission_classes = [IsAdminUser]
    serializer_class = CoachingStyleOptionSerializer
    queryset = CoachingStyleOption.objects.all().order_by('created_at')


class DashboardCoachingStyleDestroyView(DestroyAPIView):
    """
    DELETE /api/v1/dashboard/coaching-styles/<uuid:pk>/ - Delete a coaching style.
    """
    permission_classes = [IsAdminUser]
    serializer_class = CoachingStyleOptionSerializer
    queryset = CoachingStyleOption.objects.all()


class DashboardExpertiseAreaListView(ListCreateAPIView):
    """
    GET /api/v1/dashboard/expertise-areas/ - List all expertise areas.
    POST /api/v1/dashboard/expertise-areas/ - Create a new expertise area.
    """
    permission_classes = [IsAdminUser]
    serializer_class = ExpertiseAreaSerializer
    queryset = ExpertiseArea.objects.all().order_by('created_at')


class DashboardExpertiseAreaDestroyView(DestroyAPIView):
    """
    DELETE /api/v1/dashboard/expertise-areas/<uuid:pk>/ - Delete an expertise area.
    """
    permission_classes = [IsAdminUser]
    serializer_class = ExpertiseAreaSerializer
    queryset = ExpertiseArea.objects.all()


class DashboardExpertiseLevelListView(ListCreateAPIView):
    """
    GET /api/v1/dashboard/expertise-levels/ - List all expertise levels.
    POST /api/v1/dashboard/expertise-levels/ - Create a new expertise level.
    """
    permission_classes = [IsAdminUser]
    serializer_class = ExpertiseLevelSerializer
    queryset = ExpertiseLevel.objects.all().order_by('created_at')


class DashboardExpertiseLevelDestroyView(DestroyAPIView):
    """
    DELETE /api/v1/dashboard/expertise-levels/<uuid:pk>/ - Delete an expertise level.
    """
    permission_classes = [IsAdminUser]
    serializer_class = ExpertiseLevelSerializer
    queryset = ExpertiseLevel.objects.all()


from rest_framework import generics

class DashboardCoachDetailView(generics.RetrieveAPIView):
    """
    API endpoint to retrieve detailed information of a specific coach profile.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardCoachDetailSerializer

    def get_object(self):
        coach_profile_id = self.kwargs.get('pk')
        return get_coach_detail(coach_profile_id=coach_profile_id)


class DashboardCoachRejectView(GenericAPIView):
    """
    API endpoint to reject a coach application with a reason.
    """
    permission_classes = [IsAdminUser]
    serializer_class = CoachRejectSerializer

    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            reason = serializer.validated_data.get('reason')
            profile = reject_coach(coach_profile_id=pk, reason=reason)
            return Response({
                "message": "Coach application rejected successfully.",
                "status": profile.status.capitalize()
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DashboardCoachApproveView(GenericAPIView):
    """
    API endpoint to approve a coach application.
    """
    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        profile = approve_coach(coach_profile_id=pk)
        return Response({
            "message": "Coach application approved successfully.",
            "status": profile.status.capitalize()
        }, status=status.HTTP_200_OK)


class DashboardPolicyListView(ListAPIView):
    """
    GET /api/v1/dashboard/policies/ - List all policies.
    Admin only response.
    """
    permission_classes = [IsAdminUser]
    serializer_class = PolicySerializer

    def get_queryset(self):
        return get_all_policies()


class DashboardPolicyDetailView(GenericAPIView):
    """
    GET /api/v1/dashboard/policies/<str:policy_type>/ - Get specific policy.
    POST /api/v1/dashboard/policies/<str:policy_type>/ - Create or update specific policy.
    Admin only response.
    """
    permission_classes = [IsAdminUser]
    serializer_class = PolicyUpdateSerializer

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
        
        serializer = PolicySerializer(policy)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request, policy_type):
        policy_type_upper = policy_type.upper()
        if policy_type_upper not in Policy.PolicyType.values:
            return Response(
                {"error": f"Invalid policy type. Supported types are: {', '.join(Policy.PolicyType.values)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            content = serializer.validated_data.get('content')
            policy = create_or_update_policy(policy_type=policy_type_upper, content=content)
            response_serializer = PolicySerializer(policy)
            return Response(response_serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

DashboardPolicyUpdateView = DashboardPolicyDetailView



class DashboardPlanListCreateView(ListCreateAPIView):
    """
    GET /api/v1/dashboard/plans/<str:plan_type>/ - List all plans of a specific plan type.
    POST /api/v1/dashboard/plans/<str:plan_type>/ - Create a new plan of a specific plan type.
    """
    permission_classes = [IsAdminUser]
    serializer_class = PlanSerializer

    def get_queryset(self):
        plan_type = self.kwargs.get('plan_type')
        return list_plans_by_type(plan_type)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan_type = self.kwargs.get('plan_type')
        plan = create_plan(plan_type=plan_type, validated_data=serializer.validated_data)
        response_serializer = self.get_serializer(plan)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class DashboardPlanRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/ - Retrieve a specific plan.
    PUT/PATCH /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/ - Update a specific plan.
    DELETE /api/v1/dashboard/plans/<str:plan_type>/<uuid:pk>/ - Delete a specific plan.
    """
    permission_classes = [IsAdminUser]
    serializer_class = PlanSerializer

    def get_queryset(self):
        plan_type = self.kwargs.get('plan_type')
        return list_plans_by_type(plan_type)

    def get_object(self):
        queryset = self.get_queryset()
        filter_kwargs = {'id': self.kwargs.get('pk')}
        obj = get_object_or_404(queryset, **filter_kwargs)
        self.check_object_permissions(self.request, obj)
        return obj

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        plan_type = self.kwargs.get('plan_type')
        plan = update_plan(plan_type=plan_type, plan_id=instance.id, validated_data=serializer.validated_data)
        response_serializer = self.get_serializer(plan)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        plan_type = self.kwargs.get('plan_type')
        delete_plan(plan_type=plan_type, plan_id=instance.id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class DashboardPlanAvailableFeaturesView(APIView):
    """
    GET /api/v1/dashboard/plans/<str:plan_type>/features/
    List all available features and their configuration schema for a specific plan type.
    """
    permission_classes = [IsAdminUser]

    def get(self, request, plan_type, *args, **kwargs):
        plan_type_upper = validate_plan_type(plan_type)
        allowed_map = ALLOWED_PLAN_FEATURES.get(plan_type_upper, {})
        features = []
        for key in allowed_map.keys():
            cfg = FEATURE_CONFIG[key]
            features.append({
                "feature_key": cfg['key'],
                "feature_name": cfg['label'],
                "name": cfg['label'],
                "supports_uses_limit": cfg['supports_uses_limit'],
                "input_type": "toggle_and_number" if cfg['supports_uses_limit'] else "toggle",
                "description": cfg['description'],
            })
        return Response(features, status=status.HTTP_200_OK)


class DashboardSettingsView(GenericAPIView):
    """
    GET /api/v1/dashboard/settings/
    Retrieve admin settings: session commission percentage and subscription plans
    with 30-day active subscriptions count and revenue statistics.
    
    PATCH /api/v1/dashboard/settings/
    Update site session commission percentage.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardSettingsSerializer

    def get(self, request):
        settings_data = get_dashboard_settings_data()
        serializer = self.get_serializer(settings_data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = DashboardSettingsUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        commission = serializer.validated_data.get('session_commission')
        call_commission = serializer.validated_data.get('call_commission_percentage')
        text_commission = serializer.validated_data.get('text_commission_percentage')
        support_email = serializer.validated_data.get('support_email')
        update_site_session_commission(
            commission=commission,
            call_commission=call_commission,
            text_commission=text_commission,
            support_email=support_email,
        )

        settings_data = get_dashboard_settings_data()
        response_serializer = self.get_serializer(settings_data)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class DashboardNotificationSettingsView(GenericAPIView):
    """
    GET /api/v1/dashboard/notifications/settings/
    Retrieve active push notification rules settings.
    
    PATCH /api/v1/dashboard/notifications/settings/
    Update active push notification rules settings.
    """
    permission_classes = [IsAdminUser]
    serializer_class = NotificationSettingSerializer

    def get(self, request):
        settings_instance = get_notification_settings_data()
        serializer = self.get_serializer(settings_instance)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = self.get_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated_settings = update_notification_settings_data(serializer.validated_data)
        response_serializer = self.get_serializer(updated_settings)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class DashboardPushNotificationCreateView(GenericAPIView):
    """
    POST /api/v1/dashboard/notifications/push/
    Create a broadcast push notification entry with description and optional poster.
    
    GET /api/v1/dashboard/notifications/push/
    Retrieve paginated list of created push notifications.
    """
    permission_classes = [IsAdminUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    serializer_class = PushNotificationCreateSerializer

    def get(self, request):
        queryset = get_push_notifications_queryset()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = PushNotificationSerializer(page, many=True, context={'request': request})
            return self.get_paginated_response(serializer.data)
        serializer = PushNotificationSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        description = serializer.validated_data['description']
        poster = serializer.validated_data.get('poster')
        title = serializer.validated_data.get('title')

        notification = create_push_notification_entry(
            created_by=request.user,
            description=description,
            poster=poster,
            title=title
        )

        response_serializer = PushNotificationSerializer(notification, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class DashboardMarketAnalyticsStatsView(GenericAPIView):
    """
    GET /api/v1/dashboard/market-analytics/stats/
    Retrieve market analytics statistics: total_users, total_coaches, avg_session_per_user, percent_in_crisis_mode.
    """
    permission_classes = [IsAdminUser]
    serializer_class = MarketAnalyticsStatsSerializer

    def get(self, request):
        stats_data = get_market_analytics_stats()
        serializer = self.get_serializer(stats_data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardMarketAnalyticsUserView(GenericAPIView):
    """
    GET /api/v1/dashboard/market-analytics/user/
    Retrieve user demographic chart data: age_groups, genders, and emotional_states with labels and counts.
    """
    permission_classes = [IsAdminUser]
    serializer_class = MarketAnalyticsUserSerializer

    def get(self, request):
        user_data = get_market_analytics_user_data()
        serializer = self.get_serializer(user_data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardMarketAnalyticsCoachView(GenericAPIView):
    """
    GET /api/v1/dashboard/market-analytics/coach/
    Retrieve coach location distribution: top 6 locations by percentage and an 'Other' category.
    """
    permission_classes = [IsAdminUser]
    serializer_class = MarketAnalyticsCoachSerializer

    def get(self, request):
        coach_data = get_market_analytics_coach_data()
        serializer = self.get_serializer(coach_data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardMarketAnalyticsGrowthView(GenericAPIView):
    """
    GET /api/v1/dashboard/market-analytics/growth/
    Retrieve monthly user and coach registration growth metrics.
    Accepts optional query parameters: start_month, start_year, end_month, end_year, month_format.
    Defaults to the last 6 months up to the current month.
    """
    permission_classes = [IsAdminUser]
    serializer_class = UserCoachGrowthQuerySerializer

    def get(self, request):
        serializer = self.get_serializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data = get_user_coach_growth_data(
            start_year=serializer.validated_data.get('start_year'),
            start_month=serializer.validated_data.get('start_month'),
            end_year=serializer.validated_data.get('end_year'),
            end_month=serializer.validated_data.get('end_month'),
            month_format=serializer.validated_data.get('month_format', 'name')
        )
        return Response(data, status=status.HTTP_200_OK)


class DashboardMarketAnalyticsRevenueTrendView(GenericAPIView):
    """
    GET /api/v1/dashboard/market-analytics/revenue-trend/
    Retrieve monthly revenue trend metrics.
    Accepts optional query parameters: start_month, start_year, end_month, end_year, month_format.
    Defaults to the last 6 months up to the current month.
    """
    permission_classes = [IsAdminUser]
    serializer_class = RevenueTrendQuerySerializer

    def get(self, request):
        serializer = self.get_serializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data = get_revenue_trend_data(
            start_year=serializer.validated_data.get('start_year'),
            start_month=serializer.validated_data.get('start_month'),
            end_year=serializer.validated_data.get('end_year'),
            end_month=serializer.validated_data.get('end_month'),
            month_format=serializer.validated_data.get('month_format', 'name')
        )
        return Response(data, status=status.HTTP_200_OK)


class DashboardMarketAnalyticsOverviewStatsView(GenericAPIView):
    """
    GET /api/v1/dashboard/market-analytics/analytics-stats/
    Retrieve overall analytics performance statistics:
    - Last month: user growth %, revenue growth %, inactive user %, conversion rate %, active user count (MAU)
    - Active users: daily (DAU), weekly (WAU), monthly (MAU)
    - Top 3 coaches: rank, name, rating, sessions, earnings
    - Total users: total registered users count
    - Conversion tracking: signups, onboardings, started_no_contact_timer, contacted_coach
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardAnalyticsStatsResponseSerializer

    def get(self, request):
        data = get_analytics_performance_stats()
        serializer = self.get_serializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardReportListView(ListAPIView):
    """
    GET /api/v1/dashboard/reports/
    API endpoint to list user reports for the admin dashboard.
    Supports pagination, search by reason, details, user emails/names, and status filtering (pending, resolved).
    Includes all_reports_count, pending_count, and resolved_count extra fields in response.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardReportSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        search_query = self.request.query_params.get('search', None)
        status_filter = self.request.query_params.get('status', None)
        target_source_filter = self.request.query_params.get('target_source', None)
        return get_reports_list_data(
            search_query=search_query,
            status_filter=status_filter,
            target_source_filter=target_source_filter
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        counts = get_report_counts()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            response.data['all_reports_count'] = counts['all_reports_count']
            response.data['pending_count'] = counts['pending_count']
            response.data['resolved_count'] = counts['resolved_count']
            return response

        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'all_reports_count': counts['all_reports_count'],
            'pending_count': counts['pending_count'],
            'resolved_count': counts['resolved_count'],
            'results': serializer.data
        })



class DashboardReportDetailView(GenericAPIView):
    """
    GET /api/v1/dashboard/reports/<uuid:pk>/
    Retrieve single report details by ID.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardReportSerializer

    def get(self, request, pk):
        report = get_report_by_id(pk)
        serializer = self.get_serializer(report)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardReportResolveView(GenericAPIView):
    """
    POST /api/v1/dashboard/reports/<uuid:pk>/resolve/
    Mark a report as resolved with an admin resolution message.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardReportResolveSerializer

    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = serializer.validated_data.get('resolution_message', '')
        report = resolve_report(report_id=pk, resolution_message=message)
        response_serializer = DashboardReportSerializer(report, context={'request': request})
        return Response({
            'detail': 'Report resolved successfully.',
            'report': response_serializer.data
        }, status=status.HTTP_200_OK)


class DashboardReportModerateView(GenericAPIView):
    """
    POST /api/v1/dashboard/reports/<uuid:pk>/actions/
    Admin moderation actions for a report:
    - remove_post / remove_comment / hide_post
    - warn_user / suspend_user / block_user
    - send_warning / ban_from_group / resolve
    - remove_content (alias for post/comment by target_source)
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardReportModerateSerializer

    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = moderate_report(
            report_id=pk,
            action=serializer.validated_data['action'],
            resolution_message=serializer.validated_data.get('resolution_message', ''),
            also_resolve=serializer.validated_data.get('also_resolve', True),
        )
        report = get_report_by_id(pk)
        response_serializer = DashboardReportSerializer(report, context={'request': request})
        return Response(
            {
                'detail': 'Moderation action applied successfully.',
                'action_result': result,
                'report': response_serializer.data,
            },
            status=status.HTTP_200_OK,
        )


class DashboardPayoutListView(ListAPIView):
    """
    GET /api/v1/dashboard/payouts/
    List payout requests with optional filters (status, coach_id, search, start_date, end_date, ordering) and summary stats.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardPayoutRequestSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        status_filter = self.request.query_params.get('status')
        coach_id = self.request.query_params.get('coach_id')
        search = self.request.query_params.get('search')
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        ordering = self.request.query_params.get('ordering')
        return list_dashboard_payout_requests(
            status_filter=status_filter,
            coach_id=coach_id,
            search=search,
            start_date=start_date,
            end_date=end_date,
            ordering=ordering
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        coach_id = self.request.query_params.get('coach_id')
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        summary_stats = get_payout_summary_stats(
            coach_id=coach_id,
            start_date=start_date,
            end_date=end_date
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            response.data['summary_stats'] = summary_stats
            return response

        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'results': serializer.data,
            'summary_stats': summary_stats
        }, status=status.HTTP_200_OK)


class DashboardPayoutDetailView(GenericAPIView):
    """
    GET /api/v1/dashboard/payouts/<uuid:pk>/
    Retrieve full details for a payout request including coach details and wallet status.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardPayoutDetailSerializer

    def get(self, request, pk):
        detail_data = get_dashboard_payout_detail(payout_id=pk)
        serializer = self.get_serializer(detail_data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardPayoutApproveView(GenericAPIView):
    """
    POST /api/v1/dashboard/payouts/<uuid:pk>/approve/
    Approve a pending payout request, triggering Stripe Transfer to coach's connected account.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardPayoutRequestSerializer

    def post(self, request, pk):
        payout_req = approve_payout_request(admin_user=request.user, payout_id=pk)
        serializer = self.get_serializer(payout_req)
        return Response({
            "detail": "Payout request approved successfully and funds transferred via Stripe.",
            "payout": serializer.data
        }, status=status.HTTP_200_OK)


class DashboardPayoutRejectView(GenericAPIView):
    """
    POST /api/v1/dashboard/payouts/<uuid:pk>/reject/
    Reject a pending payout request and restore held funds to coach's wallet.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardPayoutRejectSerializer

    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data.get('rejection_reason', '')

        payout_req = reject_payout_request(
            admin_user=request.user,
            payout_id=pk,
            rejection_reason=reason
        )
        response_serializer = DashboardPayoutRequestSerializer(payout_req)
        return Response({
            "detail": "Payout request rejected and held funds restored to coach wallet.",
            "payout": response_serializer.data
        }, status=status.HTTP_200_OK)


class DashboardTransactionListView(ListAPIView):
    """
    GET /api/v1/dashboard/transactions/
    List WalletTransactions with optional filters (transaction_type, coach_id, search, start_date, end_date, ordering)
    and overall summary statistics for the admin dashboard.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardWalletTransactionSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        transaction_type = self.request.query_params.get('transaction_type')
        coach_id = self.request.query_params.get('coach_id')
        search = self.request.query_params.get('search')
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        ordering = self.request.query_params.get('ordering')

        return list_dashboard_transactions(
            transaction_type=transaction_type,
            coach_id=coach_id,
            search=search,
            start_date=start_date,
            end_date=end_date,
            ordering=ordering
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        coach_id = self.request.query_params.get('coach_id')
        summary_stats = get_dashboard_transaction_summary_stats(coach_id=coach_id)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            response.data['summary_stats'] = summary_stats
            return response

        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'results': serializer.data,
            'summary_stats': summary_stats
        }, status=status.HTTP_200_OK)


class DashboardPaymentListView(ListAPIView):
    """
    GET /api/v1/dashboard/payments/
    List ServicePayments with optional filters (status, coach_id, user_id, payment_method, search, start_date, end_date, ordering)
    and aggregate summary statistics for the admin dashboard.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardPaymentSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        status_filter = self.request.query_params.get('status')
        coach_id = self.request.query_params.get('coach_id')
        user_id = self.request.query_params.get('user_id')
        payment_method = self.request.query_params.get('payment_method')
        search = self.request.query_params.get('search')
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        ordering = self.request.query_params.get('ordering')

        return list_dashboard_payments(
            status_filter=status_filter,
            coach_id=coach_id,
            user_id=user_id,
            payment_method=payment_method,
            search=search,
            start_date=start_date,
            end_date=end_date,
            ordering=ordering
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        coach_id = self.request.query_params.get('coach_id')
        user_id = self.request.query_params.get('user_id')
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        summary_stats = get_dashboard_payment_summary_stats(
            coach_id=coach_id,
            user_id=user_id,
            start_date=start_date,
            end_date=end_date
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            response.data['summary_stats'] = summary_stats
            return response

        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'results': serializer.data,
            'summary_stats': summary_stats
        }, status=status.HTTP_200_OK)


class DashboardPaymentStatusUpdateView(GenericAPIView):
    """
    PATCH /api/v1/dashboard/payments/<uuid:pk>/status/
    Update the status of a service payment record (e.g. SUCCEEDED, FAILED, PENDING, REFUNDED, CANCELED).
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardPaymentStatusUpdateSerializer

    def patch(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data.get('status')

        payment = update_payment_status(payment_id=pk, new_status=new_status)
        response_serializer = DashboardPaymentSerializer(payment)
        return Response({
            "message": "Payment status updated successfully.",
            "status": payment.status,
            "payment": response_serializer.data
        }, status=status.HTTP_200_OK)


class DashboardBiddingSessionListCreateView(ListCreateAPIView):
    """
    GET  /api/v1/dashboard/bidding/ - List all bidding sessions with status, slot summaries, and participation stats.
    POST /api/v1/dashboard/bidding/ - Create a new bidding session if no active session is running.
    """
    permission_classes = [IsAdminUser]
    pagination_class = DefaultPagination

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return BiddingSessionCreateSerializer
        return BiddingSessionListSerializer

    def get_queryset(self):
        status_filter = self.request.query_params.get('status')
        search = self.request.query_params.get('search')
        ordering = self.request.query_params.get('ordering')
        return list_dashboard_bidding_sessions(
            status_filter=status_filter,
            search=search,
            ordering=ordering
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = create_bidding_session(
            data=serializer.validated_data,
            admin_user=request.user
        )
        detail_serializer = BiddingSessionDetailSerializer(session)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class DashboardCurrentBiddingSessionView(GenericAPIView):
    """
    GET /api/v1/dashboard/bidding/current/ - Retrieve currently active bidding session with all 5 slots
    and automation configuration status.
    """
    permission_classes = [IsAdminUser]
    serializer_class = BiddingSessionDetailSerializer

    def get(self, request, *args, **kwargs):
        session = get_active_dashboard_bidding_session()
        automation = get_bidding_automation_status()
        if not session:
            return Response({
                "session": None,
                "automation": automation,
                "detail": "No active bidding session found."
            }, status=status.HTTP_200_OK)
        serializer = self.get_serializer(session)
        data = dict(serializer.data)
        data["automation"] = automation
        return Response(data, status=status.HTTP_200_OK)


class DashboardBiddingAutomationView(GenericAPIView):
    """
    GET   /api/v1/dashboard/bidding/automation/ - Retrieve recurring bidding automation config.
    PATCH /api/v1/dashboard/bidding/automation/ - Update recurring bidding automation config.
    """
    permission_classes = [IsAdminUser]
    serializer_class = BiddingAutomationConfigSerializer

    def get(self, request, *args, **kwargs):
        data = get_bidding_automation_status()
        return Response(data, status=status.HTTP_200_OK)

    def patch(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = update_bidding_automation_config(
            data=serializer.validated_data,
            admin_user=request.user,
        )
        return Response(data, status=status.HTTP_200_OK)


class DashboardBiddingToggleView(GenericAPIView):
    """
    POST /api/v1/dashboard/bidding/toggle/ - Turn the automated bidding system Online or Offline.
    """
    permission_classes = [IsAdminUser]
    serializer_class = BiddingSystemToggleSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        is_enabled = serializer.validated_data['is_enabled']
        automation = toggle_bidding_system(is_enabled=is_enabled, admin_user=request.user)
        session = get_active_dashboard_bidding_session() if is_enabled else None
        session_data = BiddingSessionDetailSerializer(session).data if session else None
        return Response({
            "detail": "Bidding system is now online." if is_enabled else "Bidding system is now offline.",
            "automation": automation,
            "session": session_data,
        }, status=status.HTTP_200_OK)


class DashboardBiddingSessionDetailView(GenericAPIView):
    """
    GET   /api/v1/dashboard/bidding/<uuid:pk>/ - Retrieve comprehensive bidding session overview with all 5 slots.
    PATCH /api/v1/dashboard/bidding/<uuid:pk>/ - Partially update a bidding session and synchronize slot minimum prices.
    """
    permission_classes = [IsAdminUser]

    def get_serializer_class(self):
        if self.request.method == 'PATCH':
            return BiddingSessionUpdateSerializer
        return BiddingSessionDetailSerializer

    def get(self, request, pk, *args, **kwargs):
        session = get_dashboard_bidding_session_detail(session_id=pk)
        serializer = self.get_serializer(session)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, pk, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        session = update_bidding_session(
            session_id=pk,
            data=serializer.validated_data,
            admin_user=request.user,
        )
        detail_serializer = BiddingSessionDetailSerializer(session)
        return Response(detail_serializer.data, status=status.HTTP_200_OK)


class DashboardBiddingSlotBiddersListView(GenericAPIView):
    """
    GET /api/v1/dashboard/bidding/<uuid:pk>/slots/<int:slot_number>/bidders/ - List all coaches and bids for a specific competitive slot.
    """
    permission_classes = [IsAdminUser]

    def get(self, request, pk, slot_number, *args, **kwargs):
        bidders = list_bidders_for_slot(session_id=pk, slot_number=slot_number)
        return Response({
            "bidding_session_id": str(pk),
            "slot_number": slot_number,
            "bids_count": len(bidders),
            "bids": bidders
        }, status=status.HTTP_200_OK)


class DashboardBiddingLotteryTicketsListView(GenericAPIView):
    """
    GET /api/v1/dashboard/bidding/<uuid:pk>/lottery/tickets/ - List all ticket purchasers and individual lottery tickets for Slot 5.
    """
    permission_classes = [IsAdminUser]

    def get(self, request, pk, *args, **kwargs):
        data = list_lottery_tickets_for_session(session_id=pk)
        return Response(data, status=status.HTTP_200_OK)


class DashboardBiddingFinalizeView(GenericAPIView):
    """
    POST /api/v1/dashboard/bidding/<uuid:pk>/finalize/ - Finalize bidding session (determine winners for slots 1-4, draw lottery for slot 5).
    """
    permission_classes = [IsAdminUser]

    def post(self, request, pk, *args, **kwargs):
        session = finalize_bidding_session(session_id=pk)
        serializer = BiddingSessionDetailSerializer(session)
        return Response({
            "detail": "Bidding session successfully finalized.",
            "session": serializer.data
        }, status=status.HTTP_200_OK)


class DashboardOverviewView(GenericAPIView):
    """
    GET /api/v1/dashboard/ - Main Admin Dashboard overview.
    Returns:
    - summary_cards: 8 KPI metric cards (users, coaches, revenue, signups, bookings, texts, calls, reports)
    - recent_activity: Latest activity stream (purchases, reports, bookings, calls)
    - featured_coaches_bidding: Slots 1-5 bidding rankings & raffle winner
    - coach_approval: Pending coach applications awaiting review
    - revenue_overview: Monthly chart data + current month revenue breakdown
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardOverviewResponseSerializer

    def get(self, request, *args, **kwargs):
        data = get_dashboard_overview_data()
        serializer = self.get_serializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardFinancialStatsView(GenericAPIView):
    """
    GET /api/v1/dashboard/financial-stats/
    Retrieve key platform financial statistics for today:
    - total_payment_today: Total payment volume completed today
    - platform_earnings_today: Total platform fees earned today
    - total_pending_payouts_amount: Total pending coach payout withdrawal amount
    - open_disputes_count: Number of open disputes (dummy data until disputes system is built)
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardFinancialStatsSerializer

    def get(self, request, *args, **kwargs):
        stats_data = get_financial_stats()
        serializer = self.get_serializer(stats_data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardFinancialChartView(GenericAPIView):
    """
    GET /api/v1/dashboard/financial-stats/chart/
    Retrieve the platform financial chart series, reporting four revenue streams
    for every month in the requested range:
    - subscription: Activated subscription plan purchases
    - pay_per_minute: Per-minute coaching call billing (placeholder - see TODO)
    - credit: Prepaid coaching credit top-ups (placeholder - see TODO)
    - session: Succeeded coaching session payments

    Accepts optional query parameters: start_month, start_year, end_month, end_year.
    Defaults to the last 6 months up to the current month.

    NOTE: `pay_per_minute` and `credit` currently return placeholder values because
    no ledger exists for them yet. See apps/dashboard/services/financial_charts.py
    for the TODOs describing the queries that will replace them.
    """
    permission_classes = [IsAdminUser]
    serializer_class = FinancialChartResponseSerializer

    def get(self, request):
        query_serializer = FinancialChartQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)

        data = get_financial_chart_data(
            start_month=query_serializer.validated_data.get('start_month'),
            start_year=query_serializer.validated_data.get('start_year'),
            end_month=query_serializer.validated_data.get('end_month'),
            end_year=query_serializer.validated_data.get('end_year')
        )
        serializer = self.get_serializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)


from apps.dashboard.services.message_management import send_admin_message

class DashboardSendMessageView(GenericAPIView):
    """
    POST /api/v1/dashboard/send-message/
    Send an email message (with optional file attachment) from admin dashboard to a target user or coach.
    """
    permission_classes = [IsAdminUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    serializer_class = DashboardSendMessageSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = send_admin_message(
            user_type=serializer.validated_data['user_type'],
            target_id=serializer.validated_data['id'],
            message_title=serializer.validated_data['message_title'],
            message_body=serializer.validated_data['message_body'],
            attachment=serializer.validated_data.get('attachment'),
            admin_user=request.user
        )

        response_serializer = DashboardSendMessageResponseSerializer(result)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class DashboardAdminNotificationListView(ListAPIView):
    """
    GET /api/v1/dashboard/notifications/
    List admin notifications with pagination, search, and filters.
    Query params: search, is_read ('true'/'false'/'all'), type, date_from, date_to.
    Includes total_count, unread_count, and read_count in response.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AdminNotificationSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        search_query = self.request.query_params.get('search')
        is_read_filter = self.request.query_params.get('is_read')
        notification_type = self.request.query_params.get('type') or self.request.query_params.get('notification_type')
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        return get_admin_notifications_queryset(
            user=self.request.user,
            search_query=search_query,
            is_read_filter=is_read_filter,
            notification_type=notification_type,
            date_from=date_from,
            date_to=date_to
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        counts = get_admin_notification_counts(request.user)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            response.data['total_count'] = counts['total_count']
            response.data['unread_count'] = counts['unread_count']
            response.data['read_count'] = counts['read_count']
            return response

        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'total_count': counts['total_count'],
            'unread_count': counts['unread_count'],
            'read_count': counts['read_count'],
            'results': serializer.data
        }, status=status.HTTP_200_OK)


class DashboardAdminNotificationDetailView(RetrieveAPIView):
    """
    GET /api/v1/dashboard/notifications/<uuid:pk>/
    Retrieve single admin notification details by ID.
    DELETE /api/v1/dashboard/notifications/<uuid:pk>/
    Delete single admin notification by ID.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AdminNotificationSerializer

    def get_object(self):
        return get_admin_notification_by_id(self.kwargs['pk'], self.request.user)

    def delete(self, request, pk, *args, **kwargs):
        delete_admin_notification(str(pk), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class DashboardAdminNotificationMarkReadView(GenericAPIView):
    """
    PATCH /api/v1/dashboard/notifications/<uuid:pk>/read/
    Mark a single admin notification as read.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AdminNotificationSerializer

    def patch(self, request, pk, *args, **kwargs):
        notification = mark_admin_notification_as_read(str(pk), request.user)
        serializer = self.get_serializer(notification)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DashboardAdminNotificationBulkMarkReadView(GenericAPIView):
    """
    POST /api/v1/dashboard/notifications/mark-read/
    Mark notifications as read in bulk (specific notification_ids or mark_all=true).
    """
    permission_classes = [IsAdminUser]
    serializer_class = AdminNotificationBulkMarkReadSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        updated_count = mark_admin_notifications_as_read_bulk(
            user=request.user,
            notification_ids=serializer.validated_data.get('notification_ids'),
            mark_all=serializer.validated_data.get('mark_all', False)
        )
        counts = get_admin_notification_counts(request.user)
        return Response({
            "message": f"Successfully marked {updated_count} notification(s) as read.",
            "updated_count": updated_count,
            "unread_count": counts['unread_count'],
            "total_count": counts['total_count']
        }, status=status.HTTP_200_OK)


class DashboardAdminNotificationDeleteView(DestroyAPIView):
    """
    DELETE /api/v1/dashboard/notifications/<uuid:pk>/
    Delete a single admin notification by ID.
    """
    permission_classes = [IsAdminUser]

    def delete(self, request, pk, *args, **kwargs):
        delete_admin_notification(str(pk), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class DashboardAdminNotificationBulkDeleteView(GenericAPIView):
    """
    POST /api/v1/dashboard/notifications/bulk-delete/
    Delete notifications in bulk by IDs.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AdminNotificationBulkDeleteSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        deleted_count = delete_admin_notifications_bulk(
            user=request.user,
            notification_ids=serializer.validated_data['notification_ids']
        )
        counts = get_admin_notification_counts(request.user)
        return Response({
            "message": f"Successfully deleted {deleted_count} notification(s).",
            "deleted_count": deleted_count,
            "unread_count": counts['unread_count'],
            "total_count": counts['total_count']
        }, status=status.HTTP_200_OK)


class DashboardDiscountListCreateView(ListCreateAPIView):
    """
    GET /api/v1/dashboard/discounts/ - List all platform subscription discounts.
    Filters:
    - ?is_active=true|false
    - ?discount_type=AMOUNT|PERCENTAGE|FREE
    - ?search=name|code
    POST /api/v1/dashboard/discounts/ - Create a new discount.
    """
    permission_classes = [IsAdminUser]
    pagination_class = DefaultPagination

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return DashboardDiscountCreateUpdateSerializer
        return DashboardDiscountListSerializer

    def get_queryset(self):
        qs = Discount.objects.all().prefetch_related(
            'applicable_plans',
            'assigned_users',
            'assigned_users__profile',
            'assigned_users__coach_profile'
        ).order_by('-created_at')

        is_active = self.request.query_params.get('is_active')
        if is_active is not None:
            if is_active.lower() in ('true', '1'):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ('false', '0'):
                qs = qs.filter(is_active=False)

        discount_type = self.request.query_params.get('discount_type')
        if discount_type:
            qs = qs.filter(discount_type=discount_type.strip().upper())

        search = self.request.query_params.get('search')
        if search and search.strip():
            term = search.strip()
            qs = qs.filter(
                Q(name__icontains=term) | Q(code__icontains=term)
            )

        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        discount = serializer.save()
        output_serializer = DashboardDiscountListSerializer(discount, context={'request': request})
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)


class DashboardDiscountRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET /api/v1/dashboard/discounts/<uuid:pk>/ - Retrieve discount details.
    PUT/PATCH /api/v1/dashboard/discounts/<uuid:pk>/ - Update discount.
    DELETE /api/v1/dashboard/discounts/<uuid:pk>/ - Delete discount.
    """
    permission_classes = [IsAdminUser]

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return DashboardDiscountCreateUpdateSerializer
        return DashboardDiscountListSerializer

    def get_queryset(self):
        return Discount.objects.all().prefetch_related(
            'applicable_plans',
            'assigned_users',
            'assigned_users__profile',
            'assigned_users__coach_profile'
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        discount = serializer.save()
        output_serializer = DashboardDiscountListSerializer(discount, context={'request': request})
        return Response(output_serializer.data, status=status.HTTP_200_OK)


class DashboardCreditPackListCreateView(ListCreateAPIView):
    """
    GET /api/v1/dashboard/credit-packs/ - List all configurable credit packs.
    POST /api/v1/dashboard/credit-packs/ - Create a new credit pack (name, credits, price).
    """
    permission_classes = [IsAdminUser]
    pagination_class = DefaultPagination
    serializer_class = DashboardCreditPackSerializer

    def get_queryset(self):
        qs = CreditPack.objects.all().order_by('sort_order', 'credits', 'price', 'created_at')
        is_active = self.request.query_params.get('is_active')
        if is_active is not None:
            if is_active.lower() in ('true', '1'):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ('false', '0'):
                qs = qs.filter(is_active=False)
        search = self.request.query_params.get('search')
        if search and search.strip():
            term = search.strip()
            qs = qs.filter(Q(name__icontains=term) | Q(slug__icontains=term))
        return qs


class DashboardCreditPackRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PUT/PATCH/DELETE /api/v1/dashboard/credit-packs/<uuid:pk>/
    Manage a credit pack's name, credits, price, active state, or delete it.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DashboardCreditPackSerializer
    queryset = CreditPack.objects.all()

















