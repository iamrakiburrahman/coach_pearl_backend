from rest_framework import status
from rest_framework.response import Response
from rest_framework.generics import GenericAPIView
from apps.ai.permissions import IsAdminUser
from apps.ai.paginations import DefaultPagination
from apps.ai.serializers import (
    AIPersonalitySettingSerializer,
    AIQuickSettingSerializer,
    DailyWisdomQuoteSerializer,
    MilestoneDaySerializer,
    AIStatsOverviewSerializer,
    AIControlPanelOverviewSerializer,
    AITriggerLogSerializer,
    AIReportSerializer,
    AIReportCreateSerializer,
    AIReportStatusUpdateSerializer,
    AIReportResolveSerializer,
    AIReportWarnSerializer
)
from apps.ai.services.settings import (
    get_ai_personality_setting,
    update_ai_personality_setting,
    get_ai_quick_setting,
    update_ai_quick_setting
)
from apps.ai.services.daily_wisdom import (
    list_daily_wisdom_quotes,
    create_or_update_daily_wisdom_quote,
    delete_daily_wisdom_quote
)
from apps.ai.services.milestones import (
    list_milestone_days,
    create_or_update_milestone_day,
    delete_milestone_day
)
from apps.ai.services.stats import (
    get_ai_stats_overview,
    get_ai_control_panel_overview_data
)
from apps.ai.services.logging import log_ai_trigger
from apps.ai.services.reports import (
    list_ai_reports,
    create_ai_report,
    get_ai_report_by_id,
    update_ai_report_status,
    resolve_ai_report,
    send_ai_report_warning,
    delete_ai_report
)


class AIStatsOverviewView(GenericAPIView):
    """
    Retrieve AI stats cards (AI triggers today, success rate, active rules, average response time).
    """
    permission_classes = [IsAdminUser]
    serializer_class = AIStatsOverviewSerializer

    def get(self, request):
        data = get_ai_stats_overview()
        serializer = self.get_serializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AIPersonalitySettingView(GenericAPIView):
    """
    Retrieve or update AI Personality and Tone settings.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AIPersonalitySettingSerializer

    def get(self, request):
        setting = get_ai_personality_setting()
        serializer = self.get_serializer(setting)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = self.get_serializer(data=request.data, partial=True)
        if serializer.is_valid():
            updated = update_ai_personality_setting(serializer.validated_data, partial=True)
            return Response(self.get_serializer(updated).data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request):
        return self.patch(request)


class AIQuickSettingView(GenericAPIView):
    """
    Retrieve or update AI Quick Settings (Daily Wisdom, Follow up Milestones, Emotional Detection, Source mode).
    """
    permission_classes = [IsAdminUser]
    serializer_class = AIQuickSettingSerializer

    def get(self, request):
        setting = get_ai_quick_setting()
        serializer = self.get_serializer(setting)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = self.get_serializer(data=request.data, partial=True)
        if serializer.is_valid():
            updated = update_ai_quick_setting(serializer.validated_data, partial=True)
            return Response(self.get_serializer(updated).data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request):
        return self.patch(request)


class DailyWisdomQuoteListCreateView(GenericAPIView):
    """
    List all manual daily wisdom quotes (paginated) or create a new quote for a specific date.
    """
    permission_classes = [IsAdminUser]
    serializer_class = DailyWisdomQuoteSerializer
    pagination_class = DefaultPagination

    def get(self, request):
        quotes = list_daily_wisdom_quotes()
        page = self.paginate_queryset(quotes)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(quotes, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            date_val = serializer.validated_data['date']
            quote_val = serializer.validated_data['quote']
            created_wisdom = create_or_update_daily_wisdom_quote(quote_date=date_val, quote_text=quote_val)
            return Response(self.get_serializer(created_wisdom).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DailyWisdomQuoteDeleteView(GenericAPIView):
    """
    Delete a manual daily wisdom quote by ID.
    """
    permission_classes = [IsAdminUser]

    def delete(self, request, pk):
        delete_daily_wisdom_quote(quote_id=str(pk))
        return Response({"message": "Daily wisdom quote deleted successfully."}, status=status.HTTP_200_OK)


class MilestoneDayListCreateView(GenericAPIView):
    """
    List all milestone day quotes (paginated) or add a new milestone quote.
    """
    permission_classes = [IsAdminUser]
    serializer_class = MilestoneDaySerializer
    pagination_class = DefaultPagination

    def get(self, request):
        milestones = list_milestone_days()
        page = self.paginate_queryset(milestones)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(milestones, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            day_val = serializer.validated_data['day']
            quote_val = serializer.validated_data['quote']
            created_milestone = create_or_update_milestone_day(day=day_val, quote_text=quote_val)
            return Response(self.get_serializer(created_milestone).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class MilestoneDayDeleteView(GenericAPIView):
    """
    Delete a milestone day quote by ID.
    """
    permission_classes = [IsAdminUser]

    def delete(self, request, pk):
        delete_milestone_day(milestone_id=str(pk))
        return Response({"message": "Milestone day quote deleted successfully."}, status=status.HTTP_200_OK)


class AIControlPanelView(GenericAPIView):
    """
    Retrieve full consolidated overview for AI Control Panel UI.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AIControlPanelOverviewSerializer

    def get(self, request):
        overview_data = get_ai_control_panel_overview_data()
        serializer = self.get_serializer(overview_data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AITriggerLogCreateView(GenericAPIView):
    """
    Log an AI trigger event (for recording execution metrics).
    """
    permission_classes = [IsAdminUser]
    serializer_class = AITriggerLogSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            log_instance = log_ai_trigger(
                trigger_type=serializer.validated_data.get('trigger_type', 'general'),
                is_success=serializer.validated_data.get('is_success', True),
                response_time_seconds=serializer.validated_data.get('response_time_seconds', 0.0),
                user=request.user,
                metadata=serializer.validated_data.get('metadata', {})
            )
            return Response(self.get_serializer(log_instance).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AIReportListView(GenericAPIView):
    """
    List AI-generated reports with pagination and optional filters (user_type, is_resolved, search).
    Also supports manual creation of AI reports.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AIReportSerializer
    pagination_class = DefaultPagination

    def get(self, request):
        user_type = request.query_params.get('user_type')
        is_resolved_param = request.query_params.get('is_resolved')
        search = request.query_params.get('search')

        is_resolved = None
        if is_resolved_param is not None:
            is_resolved = is_resolved_param.lower() in ['true', '1', 'yes']

        reports = list_ai_reports(
            user_type=user_type,
            is_resolved=is_resolved,
            search=search
        )
        page = self.paginate_queryset(reports)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(reports, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = AIReportCreateSerializer(data=request.data)
        if serializer.is_valid():
            report = create_ai_report(
                user=serializer.validated_data['user'],
                message=serializer.validated_data['message'],
                user_type=serializer.validated_data.get('user_type'),
                reported_item_type=serializer.validated_data.get('reported_item_type'),
                reported_item_id=serializer.validated_data.get('reported_item_id')
            )
            return Response(AIReportSerializer(report).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AIReportDetailView(GenericAPIView):
    """
    Retrieve, update resolution status, or delete an AI report.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AIReportSerializer

    def get(self, request, pk):
        report = get_ai_report_by_id(report_id=str(pk))
        serializer = self.get_serializer(report)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, pk):
        serializer = AIReportStatusUpdateSerializer(data=request.data, partial=True)
        if serializer.is_valid():
            is_resolved = serializer.validated_data.get('is_resolved', True)
            updated_report = update_ai_report_status(report_id=str(pk), is_resolved=is_resolved)
            return Response(self.get_serializer(updated_report).data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        delete_ai_report(report_id=str(pk))
        return Response({"message": "AI report deleted successfully."}, status=status.HTTP_200_OK)


class AIReportResolveView(GenericAPIView):
    """
    Resolve an AI report with an optional resolution note.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AIReportResolveSerializer

    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            resolution_note = serializer.validated_data.get('resolution_note', '')
            resolved_report = resolve_ai_report(
                report_id=str(pk),
                resolution_note=resolution_note
            )
            return Response(AIReportSerializer(resolved_report).data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AIReportWarnView(GenericAPIView):
    """
    Send an email warning message to the user associated with an AI report.
    """
    permission_classes = [IsAdminUser]
    serializer_class = AIReportWarnSerializer

    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            warning_message = serializer.validated_data['message']
            subject = serializer.validated_data.get('subject')
            source = request.query_params.get('source')
            result = send_ai_report_warning(
                report_id=str(pk),
                warning_message=warning_message,
                subject=subject,
                source=source
            )
            return Response({
                "message": "Warning email sent successfully to the user.",
                "recipient": result["user_email"],
                "subject": result["subject"]
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



