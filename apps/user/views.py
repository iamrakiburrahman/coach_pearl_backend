from rest_framework.views import APIView
from rest_framework.generics import (
    GenericAPIView,
    ListAPIView,
    ListCreateAPIView,
    RetrieveUpdateDestroyAPIView,
    RetrieveUpdateAPIView
)
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import ValidationError, PermissionDenied, NotFound
from rest_framework.permissions import IsAuthenticated
from .serializers import UserOnboardingSerializer, JournalSerializer, UserProfileDetailSerializer
from .models import Onboarding, Journal, UserProfile
from apps.accounts.services import profile as accounts_profile_service
from .services import profile as user_profile_service
from .services.timer import create_initial_timer, get_running_timer, create_new_timer, stop_exisitng_timers
from .services.sessions import cancel_booking_session, CancellationWindowExceededError
from .paginations import DefaultPagination
from apps.main.models import DailyWisdom
from apps.ai.models import DailyWisdomQuote
from apps.ai.services.daily_wisdom import get_daily_wisdom_for_date
from apps.coaches.serializers import (
    UserBookingSessionSerializer,
    RequestRescheduleSerializer,
    RescheduleRejectSerializer,
    BookingRescheduleRequestSerializer,
)
from apps.coaches.services.bookings import get_user_sessions
from apps.coaches.services.reschedule import (
    create_reschedule_request,
    get_user_reschedule_requests,
    cancel_user_reschedule_request,
    accept_user_reschedule_request,
    reject_user_reschedule_request,
)


class UserProfileView(RetrieveUpdateAPIView):
    """
    GET  /api/v1/user/profile/ - Retrieve the logged-in user's profile.
    PUT  /api/v1/user/profile/ - Update the logged-in user's profile.
    PATCH /api/v1/user/profile/ - Partially update the logged-in user's profile.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = UserProfileDetailSerializer

    def get_object(self):
        return user_profile_service.get_or_create_user_profile(self.request.user)


class UserOnboardingView(GenericAPIView):
    serializer_class = UserOnboardingSerializer
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            onboarding = request.user.profile.onboarding
            serializer = self.get_serializer(onboarding)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except (Onboarding.DoesNotExist, UserProfile.DoesNotExist, AttributeError):
            return Response({"detail": "Onboarding data not found."}, status=status.HTTP_404_NOT_FOUND)

    def patch(self, request):
        try:
            onboarding = request.user.profile.onboarding
            serializer = self.get_serializer(onboarding, data=request.data, partial=True)
        except (Onboarding.DoesNotExist, UserProfile.DoesNotExist, AttributeError):
            serializer = self.get_serializer(data=request.data)

        if serializer.is_valid():
            no_contact_days = serializer.validated_data.get('no_contact_days', 0)
            profile, _ = UserProfile.objects.get_or_create(user=request.user)
            serializer.save(user_profile=profile)
            create_initial_timer(user=request.user, no_contact_days=no_contact_days or 0)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class HomeAPIView(GenericAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        running_timer = get_running_timer(user)
        try:
            full_name = user.profile.full_name
        except (UserProfile.DoesNotExist, AttributeError):
            full_name = None

        from apps.finance.services.entitlements import has_daily_wisdom_entitlement
        wisdom_allowed = has_daily_wisdom_entitlement(user)
        daily_wisdom_text = None
        if wisdom_allowed:
            # 1. First check today's configured daily wisdom quote
            today_wisdom = get_daily_wisdom_for_date()
            if today_wisdom and today_wisdom.quote:
                daily_wisdom_text = today_wisdom.quote
            else:
                # 2. Fall back to most recent configured DailyWisdomQuote
                latest_quote = DailyWisdomQuote.objects.order_by('-date').first()
                if latest_quote and latest_quote.quote:
                    daily_wisdom_text = latest_quote.quote
                else:
                    # 3. Fall back to legacy DailyWisdom model if present
                    legacy_wisdom = DailyWisdom.objects.filter(is_active=True).first()
                    daily_wisdom_text = legacy_wisdom.content if legacy_wisdom else None

        return Response({
            "full_name": full_name,
            "start_time": running_timer.started_at if running_timer else None,
            "daily_wisdom": daily_wisdom_text,
            "daily_wisdom_locked": not wisdom_allowed,
        }, status=status.HTTP_200_OK)

class ResetTimerView(GenericAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        try:
            profile = user.profile
        except (UserProfile.DoesNotExist, AttributeError):
            return Response({"detail": "User profile not found."}, status=status.HTTP_404_NOT_FOUND)

        stop_existing_timer = stop_exisitng_timers(user)
        if stop_existing_timer:
            print("Existing timer stopped successfully.")
        create_new_timer(user)
        return Response({"detail": "Timer reset successfully."}, status=status.HTTP_200_OK)

class UserSessionsListView(ListAPIView):
    """
    GET /api/v1/user/sessions/
    Retrieve the logged-in user's booked sessions.
    Supports optional query parameters:
    - filter: upcoming | completed | past | cancelled (defaults to all)
    - ordering: date | -date
    - search: matches coach name or coach email
    """
    permission_classes = [IsAuthenticated]
    serializer_class = UserBookingSessionSerializer
    pagination_class = DefaultPagination

    valid_filters = ('upcoming', 'completed', 'past', 'cancelled')

    def get_queryset(self):
        session_filter = self.request.query_params.get('filter') or self.kwargs.get('filter')
        if session_filter is not None and session_filter not in self.valid_filters:
            raise ValidationError({
                'filter': f"Invalid filter. Must be one of: {', '.join(self.valid_filters)}."
            })

        queryset = get_user_sessions(
            self.request.user,
            session_filter=session_filter
        )

        search_query = self.request.query_params.get('search')
        if search_query:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(coach__name__icontains=search_query) |
                Q(coach__user__email__icontains=search_query)
            )

        ordering = self.request.query_params.get('ordering')
        if ordering == '-date':
            queryset = queryset.order_by('-schedule__start_time')
        elif ordering == 'date':
            queryset = queryset.order_by('schedule__start_time')

        return queryset


class JournalListCreateView(ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = DefaultPagination
    serializer_class = JournalSerializer

    def get_queryset(self):
        user = self.request.user
        try:
            return Journal.objects.filter(user_profile=user.profile).order_by('-created_at')
        except (UserProfile.DoesNotExist, AttributeError):
            return Journal.objects.none()
    
    def perform_create(self, serializer):
        from apps.finance.services.entitlements import check_journal_entry_entitlement
        check_journal_entry_entitlement(self.request.user)
        profile, _ = UserProfile.objects.get_or_create(user=self.request.user)
        serializer.save(user_profile=profile)

class JournalRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = JournalSerializer
    lookup_field = 'id'

    def get_queryset(self):
        user = self.request.user
        try:
            return Journal.objects.filter(user_profile=user.profile)
        except (UserProfile.DoesNotExist, AttributeError):
            return Journal.objects.none()

from apps.coaches.views import JoinBookingSessionView


class CancelBookingSessionView(APIView):
    """
    POST /api/v1/user/sessions/<uuid:id>/cancel/
    or   POST /api/v1/users/sessions/<uuid:id>/cancel/
    Cancel a booked session. Enforces coach's cancellation_prior server-side.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        reason = request.data.get('cancellation_reason') or request.data.get('reason')
        try:
            result = cancel_booking_session(
                booking_id=id,
                user=request.user,
                cancellation_reason=reason
            )
            return Response(result, status=status.HTTP_200_OK)
        except CancellationWindowExceededError as exc:
            return Response(exc.detail, status=exc.status_code)
        except ValidationError as exc:
            detail = exc.detail
            if isinstance(detail, dict):
                return Response(detail, status=status.HTTP_400_BAD_REQUEST)
            return Response({"detail": str(detail)}, status=status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as exc:
            return Response({"detail": str(exc.detail)}, status=status.HTTP_403_FORBIDDEN)
        except NotFound as exc:
            return Response({"detail": str(exc.detail)}, status=status.HTTP_404_NOT_FOUND)


class RequestRescheduleSessionView(APIView):
    """
    POST /api/v1/user/sessions/<uuid:id>/reschedule/
    or   POST /api/v1/users/sessions/<uuid:id>/reschedule/
    Submit a reschedule request for an upcoming booking session.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        serializer = RequestRescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        reschedule_req = create_reschedule_request(
            user=request.user,
            booking_id=id,
            selected_date=serializer.validated_data['date'],
            start_time=serializer.validated_data['start_time'],
            reason=serializer.validated_data.get('reason')
        )
        response_serializer = BookingRescheduleRequestSerializer(reschedule_req, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class UserRescheduleRequestListView(ListAPIView):
    """
    GET /api/v1/user/sessions/reschedule-requests/
    or  GET /api/v1/users/sessions/reschedule-requests/
    List reschedule requests created by the authenticated user.
    Supports filtering by status (PENDING, ACCEPTED, REJECTED, CANCELLED, all).
    """
    permission_classes = [IsAuthenticated]
    serializer_class = BookingRescheduleRequestSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        status_filter = self.request.query_params.get('status')
        direction = self.request.query_params.get('direction')
        return get_user_reschedule_requests(
            self.request.user,
            status_filter=status_filter,
            direction=direction,
        )


class UserCancelRescheduleRequestView(APIView):
    """
    POST /api/v1/user/sessions/reschedule-requests/<uuid:id>/cancel/
    or   POST /api/v1/users/sessions/reschedule-requests/<uuid:id>/cancel/
    Cancel a pending reschedule request.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        reschedule_req = cancel_user_reschedule_request(
            user=request.user,
            request_id=id
        )
        response_serializer = BookingRescheduleRequestSerializer(reschedule_req, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class UserAcceptRescheduleRequestView(APIView):
    """
    POST /api/v1/user/sessions/reschedule-requests/<uuid:id>/accept/
    or   POST /api/v1/users/sessions/reschedule-requests/<uuid:id>/accept/
    Approve a pending coach-initiated reschedule request, moving the session schedule.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        reschedule_req = accept_user_reschedule_request(
            user=request.user,
            request_id=id,
        )
        response_serializer = BookingRescheduleRequestSerializer(reschedule_req, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class UserRejectRescheduleRequestView(APIView):
    """
    POST /api/v1/user/sessions/reschedule-requests/<uuid:id>/reject/
    or   POST /api/v1/users/sessions/reschedule-requests/<uuid:id>/reject/
    Decline a pending coach-initiated reschedule request with an optional reason.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        serializer = RescheduleRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reschedule_req = reject_user_reschedule_request(
            user=request.user,
            request_id=id,
            reason=serializer.validated_data.get('reason'),
        )
        response_serializer = BookingRescheduleRequestSerializer(reschedule_req, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_200_OK)



