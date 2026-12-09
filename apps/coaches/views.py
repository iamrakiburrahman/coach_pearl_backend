import uuid
from typing import Optional
from rest_framework import generics, permissions, status, serializers
from django.contrib.auth import get_user_model
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import CoachProfile, CoachReview

User = get_user_model()
from .serializers import (
    CoachProfileSerializer,
    SimpleCoachProfileSerializer,
    CoachCertificationSerializer,
    AvailabilitySerializer,
    UnavailabilitySerializer,
    ServiceSerializer,
    CoachReviewSerializer,
    AvailableSlotsQuerySerializer,
    AvailableSlotSerializer,
    BookServiceSerializer,
    BookingReceiptSerializer,
    ConfirmBookingPaymentSerializer,
    ConfirmBookingResponseSerializer,
    BookingSessionSerializer,
    CoachEarningStatsSerializer,
    MonthlyEarningQuerySerializer,
    CoachMonthlyEarningResponseSerializer,
    ConnectStripeRequestSerializer,
    ConnectStripeResponseSerializer,
    CoachStripeAccountDetailSerializer,
    CoachWalletOverviewSerializer,
    CreatePayoutRequestSerializer,
    PayoutRequestSerializer,
    CompleteBookingResponseSerializer,
    CoachBidCreateSerializer,
    LotteryTicketBuySerializer,
    LotteryTicketVerifySerializer,
    JoinBookingSessionRequestSerializer,
    JoinBookingSessionResponseSerializer,
    CoachActiveStatusSerializer,
    CoachActiveStatusResponseSerializer,
    RequestRescheduleSerializer,
    BookingRescheduleRequestSerializer,
    RescheduleRejectSerializer
)
from .services import coaches as coach_service
from .services.bookings import get_available_slots, initiate_booking, confirm_booking_payment, get_upcoming_sessions, complete_booking_session
from .services.reschedule import (
    create_coach_reschedule_request,
    get_coach_reschedule_requests,
    accept_reschedule_request,
    reject_reschedule_request,
    cancel_user_reschedule_request,
)
from .services.session_call import join_booking_session
from .services.stripe_connect import (
    generate_connect_account_link,
    get_stripe_account_details,
    sync_stripe_account
)
from .services.wallet import (
    get_coach_wallet_overview,
    create_payout_request,
    list_coach_payout_history
)
from .services.bidding import (
    get_active_bidding_session_for_coach,
    place_or_update_coach_bid,
    create_lottery_ticket_checkout,
    complete_lottery_ticket_purchase,
    get_coach_bidding_history,
    get_currently_featured_coaches
)
from apps.user.paginations import DefaultPagination
from .permissions import IsCoach, IsVerifiedCoach, IsUser


class CoachProfileView(generics.RetrieveUpdateAPIView):
    """
    GET /api/v1/coaches/profile/ - Retrieve the logged-in coach's profile.
    PATCH /api/v1/coaches/profile/ - Update the logged-in coach's profile.
    """
    permission_classes = [IsCoach]
    serializer_class = CoachProfileSerializer

    def get_object(self):
        return coach_service.get_or_create_coach_profile(self.request.user)

    def perform_update(self, serializer):
        current_obj = self.get_object()
        was_completed = current_obj.profile_completed
        instance = serializer.save()
        if not was_completed and instance.profile_completed:
            try:
                from apps.dashboard.services.admin_notification_service import create_admin_notification
                from apps.main.models import AdminNotification
                coach_name = instance.name or instance.user.email
                create_admin_notification(
                    title=f"Coach Application Submitted: {coach_name}",
                    message=f"Coach {coach_name} has completed their onboarding application and is pending approval.",
                    notification_type=AdminNotification.NotificationType.COACH_APPLICATION,
                    target_id=str(instance.id),
                    metadata={"coach_id": str(instance.id), "user_id": str(instance.user_id)}
                )
            except Exception:
                pass



class CoachCertificationListCreateView(generics.ListCreateAPIView):
    """
    GET /api/v1/coaches/certifications/ - List certifications.
    POST /api/v1/coaches/certifications/ - Upload a new certification.
    """
    permission_classes = [IsCoach]
    serializer_class = CoachCertificationSerializer

    def get_queryset(self):
        coach_profile = coach_service.get_or_create_coach_profile(self.request.user)
        return coach_profile.certifications.all()

    def post(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        cert = coach_service.add_certification(
            coach_profile=coach_profile,
            file=serializer.validated_data['file'],
            name=serializer.validated_data.get('name')
        )
        response_serializer = self.get_serializer(cert)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class CoachCertificationDestroyView(generics.DestroyAPIView):
    """
    DELETE /api/v1/coaches/certifications/<uuid:id>/ - Delete a certification.
    """
    permission_classes = [IsCoach]
    serializer_class = CoachCertificationSerializer

    def delete(self, request, *args, **kwargs):
        cert_id = kwargs.get('id')
        coach_service.delete_certification(request.user, cert_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AvailabilityListCreateView(generics.ListCreateAPIView):
    """
    GET /api/v1/coaches/availabilities/ - List all availabilities.
    POST /api/v1/coaches/availabilities/ - Create a new availability slot.
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = AvailabilitySerializer

    def get_queryset(self):
        coach_profile = coach_service.get_or_create_coach_profile(self.request.user)
        return coach_profile.availabilities.all()

    def post(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        avail = coach_service.add_availability(
            coach_profile=coach_profile,
            day_of_week=serializer.validated_data['day_of_week'],
            start_time=serializer.validated_data['start_time'],
            end_time=serializer.validated_data['end_time']
        )
        response_serializer = self.get_serializer(avail)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class AvailabilityDestroyView(generics.DestroyAPIView):
    """
    DELETE /api/v1/coaches/availabilities/<uuid:id>/ - Delete an availability slot.
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = AvailabilitySerializer

    def delete(self, request, *args, **kwargs):
        avail_id = kwargs.get('id')
        coach_service.delete_availability(request.user, avail_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UnavailabilityListCreateView(generics.ListCreateAPIView):
    """
    GET /api/v1/coaches/unavailabilities/ - List all unavailability dates/times.
    POST /api/v1/coaches/unavailabilities/ - Create a new unavailability period.
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = UnavailabilitySerializer

    def get_queryset(self):
        coach_profile = coach_service.get_or_create_coach_profile(self.request.user)
        return coach_profile.unavailabilities.all()

    def post(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        unavail = coach_service.add_unavailability(
            coach_profile=coach_profile,
            start_date=serializer.validated_data['start_date'],
            end_date=serializer.validated_data['end_date'],
            start_time=serializer.validated_data['start_time'],
            end_time=serializer.validated_data['end_time']
        )
        response_serializer = self.get_serializer(unavail)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class UnavailabilityDestroyView(generics.DestroyAPIView):
    """
    DELETE /api/v1/coaches/unavailabilities/<uuid:id>/ - Delete an unavailability period.
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = UnavailabilitySerializer

    def delete(self, request, *args, **kwargs):
        unavail_id = kwargs.get('id')
        coach_service.delete_unavailability(request.user, unavail_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ServiceListCreateView(generics.ListCreateAPIView):
    """
    GET /api/v1/coaches/services/ - List all services.
    POST /api/v1/coaches/services/ - Create a new service option.
    """
    serializer_class = ServiceSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsVerifiedCoach()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        coach_id = self.request.query_params.get('coach_id')
        if coach_id:
            from .models import Service
            return Service.objects.filter(coach__user_id=coach_id, is_active=True)
        if self.request.user.role == 'coach':
            coach_profile = coach_service.get_or_create_coach_profile(self.request.user)
            return coach_profile.services.all()
        from .models import Service
        return Service.objects.none()

    def perform_create(self, serializer):
        coach_profile = coach_service.get_or_create_coach_profile(self.request.user)
        serializer.save(coach=coach_profile)



class ServiceDestroyView(generics.DestroyAPIView):
    """
    DELETE /api/v1/coaches/services/<uuid:id>/ - Delete a service.
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = ServiceSerializer

    def delete(self, request, *args, **kwargs):
        service_id = kwargs.get('id')
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        service = get_object_or_404(coach_profile.services.all(), id=service_id)
        service.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ServiceBulkSaveView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/services/bulk/ - Sync multiple services at once.
    Creates new services (if no 'id' provided), updates existing ones, and deletes
    any of the coach's services not included in the payload.
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = ServiceSerializer

    def post(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        data = request.data
        if not isinstance(data, list):
            return Response({"detail": "Expected a list of services."}, status=status.HTTP_400_BAD_REQUEST)

        updated_services = coach_service.bulk_sync_services(
            coach_profile=coach_profile,
            services_data=data,
            serializer_class=self.serializer_class
        )

        response_serializer = self.get_serializer(updated_services, many=True)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

class CoachListView(generics.ListAPIView):
    """
    GET /api/v1/coaches/ - List all coaches with their profiles.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SimpleCoachProfileSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        query = self.request.query_params.get('query', None)
        return coach_service.get_coach_list(query=query, user=self.request.user)


class CoachProfileDetailView(generics.RetrieveAPIView):
    """
    GET /api/v1/coaches/profile/<uuid:id>/ - Retrieve any coach's profile by their user ID.
    Publicly readable so deep-linked guests can preview a coach before signing up.
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = CoachProfileSerializer

    def get_object(self):
        from django.http import Http404
        from apps.friends.services.friends import is_blocked_bidirectional

        user_id = self.kwargs.get('id')
        coach_profile = get_object_or_404(CoachProfile, user_id=user_id)

        is_authenticated = bool(self.request.user and self.request.user.is_authenticated)
        if is_authenticated and is_blocked_bidirectional(self.request.user, coach_profile.user):
            raise Http404("No CoachProfile matches the given query.")

        if not is_authenticated or self.request.user != coach_profile.user:
            if not coach_profile.verified or coach_profile.status != CoachProfile.CoachStatus.APPROVED or not coach_profile.user.is_active:
                raise Http404("No CoachProfile matches the given query.")

        return coach_profile


class CoachReviewListCreateView(generics.ListCreateAPIView):
    """
    GET /api/v1/coaches/profile/<uuid:id>/reviews/ - List all reviews of the coach, paginated.
    POST /api/v1/coaches/profile/<uuid:id>/reviews/ - Create a review for the coach (only 'user' role).
    """
    serializer_class = CoachReviewSerializer
    pagination_class = DefaultPagination

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsUser()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        coach_user_id = self.kwargs.get('id')
        coach_profile = get_object_or_404(CoachProfile, user_id=coach_user_id)
        return coach_profile.reviews.select_related('user', 'user__profile').all().order_by('-created_at')

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        coach_user_id = self.kwargs.get('id')

        # Get stats from service layer
        stats = coach_service.get_coach_review_stats(coach_user_id)
        total_ratings = stats['total_ratings']
        average_rating = stats['average_rating']

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            # Add extra fields to the paginated response
            response.data['total_ratings'] = total_ratings
            response.data['average_rating'] = average_rating
            return response

        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'results': serializer.data,
            'total_ratings': total_ratings,
            'average_rating': average_rating
        })


class AvailableSlotsListView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/services/available-slots/
    Retrieve available slot timings for a coach's service on a specific date.
    Query parameters:
    - service_id (UUID): UUID of the Service
    - date (YYYY-MM-DD): The date to check availability for (must be today or future date)
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = AvailableSlotSerializer

    def get(self, request, *args, **kwargs):
        # Validate query parameters using serializer
        query_serializer = AvailableSlotsQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)

        service_id = query_serializer.validated_data['service_id']
        selected_date = query_serializer.validated_data['date']

        # Call service layer to calculate slots
        slots = get_available_slots(service_id=service_id, selected_date=selected_date)

        # Serialize response data
        response_serializer = self.get_serializer(slots, many=True)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class BookServiceView(generics.CreateAPIView):
    """
    POST /api/v1/coaches/services/book/
    Initiate booking and payment for a slot.
    Only users with the role 'user' can create bookings.
    """
    permission_classes = [IsUser]
    serializer_class = BookingReceiptSerializer

    def post(self, request, *args, **kwargs):
        # Validate request payload using serializer
        serializer = BookServiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service_id = serializer.validated_data['service_id']
        selected_date = serializer.validated_data['date']
        start_time = serializer.validated_data['start_time']

        # Call service layer to perform booking and generate payment
        booking_data = initiate_booking(
            user=request.user,
            service_id=service_id,
            selected_date=selected_date,
            start_time=start_time,
            payment_mode=serializer.validated_data.get('payment_mode', 'checkout_session'),
        )

        response_serializer = self.get_serializer(booking_data)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class ConfirmBookingPaymentView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/services/book/confirm/
    Verify and confirm a PENDING booking after Stripe PaymentSheet or Checkout completion.
    """
    permission_classes = [IsUser]
    serializer_class = ConfirmBookingPaymentSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = confirm_booking_payment(
            user=request.user,
            booking_id=serializer.validated_data['booking_id'],
        )
        response_serializer = ConfirmBookingResponseSerializer(result)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class UpcomingSessionsListView(generics.ListAPIView):
    """
    GET /api/v1/coaches/sessions/upcoming/
    Retrieve a list of upcoming booked sessions for the authenticated coach.
    Only users with the 'coach' role can access this endpoint.
    """
    permission_classes = [IsCoach]
    serializer_class = BookingSessionSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        coach_profile = coach_service.get_or_create_coach_profile(self.request.user)
        queryset = get_upcoming_sessions(coach_profile)

        search_query = self.request.query_params.get('search')
        if search_query:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(user__profile__full_name__icontains=search_query) |
                Q(user__email__icontains=search_query)
            )

        ordering = self.request.query_params.get('ordering')
        if ordering == '-date':
            queryset = queryset.order_by('-schedule__start_time')
        elif ordering == 'date':
            queryset = queryset.order_by('schedule__start_time')

        return queryset


class CoachEarningStatsView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/stats/earning/
    Retrieve earning statistics for the logged-in coach.
    Only users with the 'coach' role can access this.
    """
    permission_classes = [IsCoach]
    serializer_class = CoachEarningStatsSerializer

    def get(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        stats = coach_service.get_coach_earning_stats(coach_profile)
        serializer = self.get_serializer(stats)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CoachMonthlyEarningView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/stats/monthly-earning/
    Retrieve monthly earning details for the logged-in coach.
    Accepts query parameters:
    - month / selected_month: integer (1-12), month name ('April', 'apr'), or 'YYYY-MM'
    - year / selected_year: integer (e.g. 2026)
    - date: string in 'YYYY-MM' or 'YYYY-MM-DD' format
    If not provided, defaults to the current month and year.
    Only users with the 'coach' role can access this.
    """
    permission_classes = [IsCoach]
    serializer_class = CoachMonthlyEarningResponseSerializer

    def get(self, request, *args, **kwargs):
        # Validate query parameters
        query_serializer = MonthlyEarningQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)

        from django.utils.timezone import now
        current_time = now()

        month = query_serializer.validated_data.get('month') or current_time.month
        year = query_serializer.validated_data.get('year') or current_time.year

        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        data = coach_service.get_coach_monthly_earnings(coach_profile, year=year, month=month)
        serializer = self.get_serializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class OnboardingOptionsView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/onboarding/options/
    Retrieve available list of coaching styles, expertise areas, and expertise levels.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request, *args, **kwargs):
        from .models import CoachingStyleOption, ExpertiseArea, ExpertiseLevel
        from .serializers import CoachingStyleOptionSerializer, ExpertiseAreaSerializer, ExpertiseLevelSerializer

        styles = CoachingStyleOption.objects.all().order_by('created_at')
        areas = ExpertiseArea.objects.all().order_by('created_at')
        levels = ExpertiseLevel.objects.all().order_by('created_at')

        return Response({
            "coaching_styles": CoachingStyleOptionSerializer(styles, many=True).data,
            "expertise_areas": ExpertiseAreaSerializer(areas, many=True).data,
            "expertise_levels": ExpertiseLevelSerializer(levels, many=True).data
        }, status=status.HTTP_200_OK)


class ConnectStripeView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/connect-stripe/
    Trigger Stripe Connect onboarding flow for the authenticated coach. Creates a connected
    account in Stripe/database if not already present, and returns the onboarding Account Link URL.

    GET /api/v1/coaches/connect-stripe/
    Retrieve current status of the coach's connected Stripe account, including payout readiness
    and Express dashboard login link if active.
    """
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsVerifiedCoach()]
        return [IsCoach()]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return ConnectStripeRequestSerializer
        return CoachStripeAccountDetailSerializer

    def post(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        data = generate_connect_account_link(coach_profile=coach_profile)
        return Response(data, status=status.HTTP_200_OK)

    def get(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        # Check if sync query param is provided
        if request.query_params.get('sync') == 'true':
            try:
                sync_stripe_account(coach_profile)
            except Exception:
                pass

        data = get_stripe_account_details(coach_profile=coach_profile)
        return Response(data, status=status.HTTP_200_OK)

    def delete(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        stripe_account = getattr(coach_profile, 'stripe_account', None)
        if not stripe_account:
            return Response({"detail": "No connected Stripe account found."}, status=status.HTTP_404_NOT_FOUND)

        stripe_account.delete()
        return Response({"detail": "Stripe connected account successfully deleted."}, status=status.HTTP_200_OK)


class CoachWalletView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/wallet/
    Retrieve wallet balance (pending, withdrawable, total), stripe connection status,
    recent transactions, and recent payouts for the authenticated coach.
    """
    permission_classes = [IsCoach]
    serializer_class = CoachWalletOverviewSerializer

    def get(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        data = get_coach_wallet_overview(coach_profile=coach_profile)
        serializer = self.get_serializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CoachPayoutRequestView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/payout/request/
    Request a payout from withdrawable balance to connected Stripe account.
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = CreatePayoutRequestSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        amount = serializer.validated_data['amount']
        coach_profile = coach_service.get_or_create_coach_profile(request.user)

        payout_req = create_payout_request(coach_profile=coach_profile, amount=amount)
        response_serializer = PayoutRequestSerializer(payout_req)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class CoachPayoutHistoryView(generics.ListAPIView):
    """
    GET /api/v1/coaches/payout/history/
    List all payout requests for the authenticated coach.
    """
    permission_classes = [IsCoach]
    serializer_class = PayoutRequestSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        coach_profile = coach_service.get_or_create_coach_profile(self.request.user)
        return list_coach_payout_history(coach_profile=coach_profile)


class CoachCompleteBookingView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/sessions/<uuid:id>/complete/
    Mark a booking session as completed and release pending wallet funds into withdrawable balance.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CompleteBookingResponseSerializer

    def post(self, request, *args, **kwargs):
        booking_id = kwargs.get('id')
        booking = complete_booking_session(booking_id=booking_id, user=request.user)
        return Response({
            "id": booking.id,
            "status": booking.status,
            "detail": "Booking session marked as completed. Funds released to coach withdrawable balance."
        }, status=status.HTTP_200_OK)


class ActiveBiddingSessionView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/bidding/active/
    Retrieve the currently active bidding session with minimum slot prices,
    current highest bids, and the requesting coach's own bids/tickets.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        coach_profile = None
        if request.user.role == 'coach':
            coach_profile = coach_service.get_or_create_coach_profile(request.user)

        data = get_active_bidding_session_for_coach(coach=coach_profile)
        if not data:
            return Response({
                "session": None,
                "detail": "There is no active bidding session at this time."
            }, status=status.HTTP_200_OK)

        return Response(data, status=status.HTTP_200_OK)


class CoachPlaceBidView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/bidding/bid/
    Place or update a bid for a competitive featured slot (1 to 4).
    Payload:
    - slot: integer (1 to 4)
    - amount: decimal (e.g. 250.00)
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = CoachBidCreateSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        slot_number = serializer.validated_data['slot']
        amount = serializer.validated_data['amount']

        bid = place_or_update_coach_bid(
            coach=coach_profile,
            slot_number=slot_number,
            amount=amount
        )

        return Response({
            "detail": f"Successfully placed bid of ${bid.amount:.2f} for Slot #{slot_number}.",
            "bid": {
                "id": str(bid.id),
                "bidding_session_id": str(bid.bidding_session_id),
                "slot_number": slot_number,
                "amount": f"{bid.amount:.2f}",
                "status": bid.status,
                "updated_at": bid.updated_at
            }
        }, status=status.HTTP_200_OK)


class CoachBuyLotteryTicketsView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/bidding/lottery/buy/
    Initiate purchase of lottery tickets for Slot 5.
    Payload:
    - ticket_count: integer (minimum 1)
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = LotteryTicketBuySerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        ticket_count = serializer.validated_data['ticket_count']

        checkout_data = create_lottery_ticket_checkout(
            coach=coach_profile,
            ticket_count=ticket_count
        )

        return Response(checkout_data, status=status.HTTP_201_CREATED)


class CoachVerifyLotteryPurchaseView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/bidding/lottery/verify-purchase/
    Complete / verify lottery ticket purchase (creates individual tickets).
    Payload:
    - purchase_id: UUID or transaction_id string
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = LotteryTicketVerifySerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        purchase_id = serializer.validated_data['purchase_id']
        purchase = complete_lottery_ticket_purchase(purchase_id_or_tx=purchase_id, status_val="SUCCEEDED")

        return Response({
            "detail": f"Successfully fulfilled {purchase.quantity} lottery tickets.",
            "purchase_id": str(purchase.id),
            "quantity": purchase.quantity,
            "total_amount": f"{purchase.total_amount:.2f}",
            "status": purchase.status
        }, status=status.HTTP_200_OK)


class CoachBiddingHistoryView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/bidding/my-history/
    Retrieve bidding and lottery ticket participation history for the authenticated coach.
    """
    permission_classes = [IsCoach]

    def get(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        history = get_coach_bidding_history(coach=coach_profile)
        return Response(history, status=status.HTTP_200_OK)


class FeaturedCoachesView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/featured/
    Public endpoint returning the 5 featured coaches in slots 1 to 5 for the active featured window.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request, *args, **kwargs):
        data = get_currently_featured_coaches()
        return Response(data, status=status.HTTP_200_OK)


class JoinBookingSessionView(generics.GenericAPIView):
    """
    POST/GET /api/v1/coaches/sessions/<uuid:id>/join-session/
    POST/GET /api/v1/coaches/sessions/join-session/

    Join an Agora RTC audio/video session for a booking.
    Accessible to both the coach and the client user starting 5 minutes before scheduled start time
    until the session end time.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = JoinBookingSessionResponseSerializer

    def _resolve_session_id(self, request, kwargs) -> uuid.UUID:
        session_id_str = kwargs.get('id') or kwargs.get('session_id')
        if not session_id_str and hasattr(request, 'data') and isinstance(request.data, dict):
            session_id_str = request.data.get('session_id') or request.data.get('booking_id')
        if not session_id_str:
            session_id_str = request.query_params.get('session_id') or request.query_params.get('booking_id')

        if not session_id_str:
            raise serializers.ValidationError({"session_id": "Session/Booking ID is required."})

        try:
            return uuid.UUID(str(session_id_str))
        except (ValueError, TypeError):
            raise serializers.ValidationError({"session_id": "Invalid UUID format for session_id."})

    def _resolve_uid(self, request) -> Optional[int]:
        uid_val = None
        if hasattr(request, 'data') and isinstance(request.data, dict):
            uid_val = request.data.get('uid')
        if uid_val is None:
            uid_val = request.query_params.get('uid')
        if uid_val is not None:
            try:
                uid_int = int(uid_val)
                if uid_int > 0:
                    return uid_int
            except (ValueError, TypeError):
                pass
        return None

    def post(self, request, *args, **kwargs):
        session_id = self._resolve_session_id(request, kwargs)
        uid = self._resolve_uid(request)
        data = join_booking_session(user=request.user, session_id=session_id, uid=uid)
        response_serializer = self.get_serializer(data)
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    def get(self, request, *args, **kwargs):
        session_id = self._resolve_session_id(request, kwargs)
        uid = self._resolve_uid(request)
        data = join_booking_session(user=request.user, session_id=session_id, uid=uid)
        response_serializer = self.get_serializer(data)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


from apps.coaches.serializers import (
    CoachColdMessageCreditSerializer,
    CoachFollowUpSerializer,
    CoachFollowUpCreateSerializer,
    CoachFollowUpUpdateSerializer,
    CoachFollowUpOptionSerializer,
)
from apps.coaches.services.credit import get_coach_credit_overview
from apps.coaches.services.follow_up import (
    list_coach_follow_ups,
    get_coach_follow_up_by_id,
    get_available_follow_up_frequencies,
    save_coach_follow_up,
    save_bulk_coach_follow_ups,
    update_coach_follow_up,
    delete_coach_follow_up,
)

class CoachColdMessageCreditView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/cold-messages/credits/
    (also available at /api/v1/coaches/credits/balance/)
    Retrieve the current cold message credit balance for the authenticated coach.
    """
    permission_classes = [IsCoach]
    serializer_class = CoachColdMessageCreditSerializer

    def get(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        credit_data = get_coach_credit_overview(coach_profile=coach_profile)
        serializer = self.get_serializer(credit_data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CoachCreditPackListView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/credits/packs/
    List available Stripe cold-message credit packs and current coach balance.
    """
    permission_classes = [IsCoach]

    def get(self, request, *args, **kwargs):
        from .services.credit import list_coach_credit_packs
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        return Response(list_coach_credit_packs(coach_profile), status=status.HTTP_200_OK)


class CoachCreditCheckoutView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/credits/checkout/
    Initiate payment for purchasing a coach credit pack (supports saved card auto-charge).
    """
    permission_classes = [IsCoach]

    def post(self, request, *args, **kwargs):
        from .services.credit import initiate_coach_credit_checkout
        pack_id = request.data.get('pack_id')
        if not pack_id:
            return Response({"pack_id": "This field is required."}, status=status.HTTP_400_BAD_REQUEST)
        raw_use_saved = request.data.get('use_saved_card', True)
        if isinstance(raw_use_saved, str):
            use_saved_card = raw_use_saved.strip().lower() not in ('false', '0', 'no')
        else:
            use_saved_card = bool(raw_use_saved)
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        data = initiate_coach_credit_checkout(
            coach_profile=coach_profile,
            pack_id=str(pack_id),
            use_saved_card=use_saved_card,
        )
        return Response(data, status=status.HTTP_201_CREATED)


class CoachCreditConfirmView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/credits/confirm/
    Verify Stripe PaymentIntent and grant purchased credits to the coach.
    """
    permission_classes = [IsCoach]

    def post(self, request, *args, **kwargs):
        from .services.credit import confirm_coach_credit_purchase
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        result = confirm_coach_credit_purchase(
            coach_profile=coach_profile,
            purchase_id=request.data.get('purchase_id'),
            payment_intent_id=request.data.get('payment_intent_id'),
        )
        return Response(result, status=status.HTTP_200_OK)


class CoachFollowUpListCreateView(generics.GenericAPIView):
    """
    GET  /api/v1/coaches/follow-ups/ - List all follow-up configurations for the coach.
    POST /api/v1/coaches/follow-ups/ - Create or update follow-up configuration for one or multiple frequencies.
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = CoachFollowUpSerializer

    def get(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        frequency = request.query_params.get('frequency')
        follow_ups = list_coach_follow_ups(coach_profile=coach_profile, frequency=frequency)
        serializer = self.get_serializer(follow_ups, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        in_serializer = CoachFollowUpCreateSerializer(data=request.data)
        in_serializer.is_valid(raise_exception=True)
        validated_data = in_serializer.validated_data

        message = validated_data['message']
        is_active = validated_data.get('is_active', True)
        frequencies = validated_data.get('frequencies')
        frequency = validated_data.get('frequency')

        if frequencies:
            saved_items = save_bulk_coach_follow_ups(
                coach_profile=coach_profile,
                frequencies=frequencies,
                message=message,
                is_active=is_active
            )
            out_serializer = self.get_serializer(saved_items, many=True)
            return Response(out_serializer.data, status=status.HTTP_201_CREATED)
        else:
            saved_item = save_coach_follow_up(
                coach_profile=coach_profile,
                frequency=frequency,
                message=message,
                is_active=is_active
            )
            out_serializer = self.get_serializer(saved_item)
            return Response(out_serializer.data, status=status.HTTP_201_CREATED)


class CoachFollowUpDetailView(generics.GenericAPIView):
    """
    GET    /api/v1/coaches/follow-ups/<uuid:id>/ - Retrieve single follow-up configuration.
    PATCH  /api/v1/coaches/follow-ups/<uuid:id>/ - Update message and/or active status.
    DELETE /api/v1/coaches/follow-ups/<uuid:id>/ - Delete follow-up configuration.
    """
    permission_classes = [IsVerifiedCoach]
    serializer_class = CoachFollowUpSerializer

    def get(self, request, id, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        follow_up = get_coach_follow_up_by_id(coach_profile, id)
        serializer = self.get_serializer(follow_up)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, id, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        in_serializer = CoachFollowUpUpdateSerializer(data=request.data, partial=True)
        in_serializer.is_valid(raise_exception=True)
        updated_follow_up = update_coach_follow_up(
            coach_profile=coach_profile,
            follow_up_id=id,
            message=in_serializer.validated_data.get('message'),
            is_active=in_serializer.validated_data.get('is_active')
        )
        serializer = self.get_serializer(updated_follow_up)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, id, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        delete_coach_follow_up(coach_profile, id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CoachFollowUpOptionsView(generics.GenericAPIView):
    """
    GET /api/v1/coaches/follow-ups/options/
    Retrieve available follow-up frequency choices and current configuration status for the coach.
    """
    permission_classes = [IsCoach]
    serializer_class = CoachFollowUpOptionSerializer

    def get(self, request, *args, **kwargs):
        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        options = get_available_follow_up_frequencies(coach_profile=coach_profile)
        serializer = self.get_serializer(options, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CoachActiveStatusToggleView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/profile/status/
    PATCH /api/v1/coaches/profile/status/
    Deactivate or reactivate the authenticated coach's profile.
    Payload (optional):
    - action: "inactive" | "active" | "deactivate" | "reactivate"
    If action is omitted, toggles between approved (active) and inactive.
    """
    permission_classes = [IsCoach]
    serializer_class = CoachActiveStatusSerializer

    def post(self, request, *args, **kwargs):
        return self._handle_toggle(request)

    def patch(self, request, *args, **kwargs):
        return self._handle_toggle(request)

    def _handle_toggle(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        coach_profile = coach_service.get_or_create_coach_profile(request.user)
        action = serializer.validated_data.get('action')

        updated_profile = coach_service.toggle_coach_active_status(
            coach_profile=coach_profile,
            action=action
        )

        is_active = updated_profile.status == CoachProfile.CoachStatus.APPROVED
        msg = "Account reactivated successfully." if is_active else "Account deactivated successfully."

        response_data = {
            "status": updated_profile.status,
            "is_active": is_active,
            "message": msg
        }
        resp_serializer = CoachActiveStatusResponseSerializer(response_data)
        return Response(resp_serializer.data, status=status.HTTP_200_OK)


class CoachRescheduleRequestListView(generics.ListAPIView):
    """
    GET /api/v1/coaches/sessions/reschedule-requests/
    List reschedule requests for coaching sessions belonging to the authenticated coach.
    Supports filtering by status (PENDING, ACCEPTED, REJECTED, CANCELLED, all).
    """
    permission_classes = [IsCoach]
    serializer_class = BookingRescheduleRequestSerializer
    pagination_class = DefaultPagination

    def get_queryset(self):
        status_filter = self.request.query_params.get('status')
        direction = self.request.query_params.get('direction')
        return get_coach_reschedule_requests(
            self.request.user,
            status_filter=status_filter,
            direction=direction,
        )


class CoachRequestRescheduleSessionView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/sessions/<uuid:id>/reschedule/
    Submit a reschedule request from the coach to the client for an upcoming session.
    """
    permission_classes = [IsCoach]
    serializer_class = RequestRescheduleSerializer

    def post(self, request, id):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        reschedule_req = create_coach_reschedule_request(
            coach_user=request.user,
            booking_id=id,
            selected_date=serializer.validated_data['date'],
            start_time=serializer.validated_data['start_time'],
            reason=serializer.validated_data.get('reason'),
        )
        response_serializer = BookingRescheduleRequestSerializer(reschedule_req, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class CoachCancelRescheduleRequestView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/sessions/reschedule-requests/<uuid:id>/cancel/
    Cancel a pending reschedule request created by the coach.
    """
    permission_classes = [IsCoach]
    serializer_class = BookingRescheduleRequestSerializer

    def post(self, request, id):
        reschedule_req = cancel_user_reschedule_request(
            user=request.user,
            request_id=id,
        )
        serializer = self.get_serializer(reschedule_req, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)


class CoachAcceptRescheduleRequestView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/sessions/reschedule-requests/<uuid:id>/accept/
    Accept a pending reschedule request, moving the session schedule to the requested time.
    """
    permission_classes = [IsCoach]
    serializer_class = BookingRescheduleRequestSerializer

    def post(self, request, id):
        reschedule_req = accept_reschedule_request(
            coach_user=request.user,
            request_id=id
        )
        serializer = self.get_serializer(reschedule_req)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CoachRejectRescheduleRequestView(generics.GenericAPIView):
    """
    POST /api/v1/coaches/sessions/reschedule-requests/<uuid:id>/reject/
    Reject a pending reschedule request with an optional reason.
    """
    permission_classes = [IsCoach]
    serializer_class = RescheduleRejectSerializer

    def post(self, request, id):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data.get('reason')

        reschedule_req = reject_reschedule_request(
            coach_user=request.user,
            request_id=id,
            reason=reason
        )
        response_serializer = BookingRescheduleRequestSerializer(reschedule_req, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_200_OK)









