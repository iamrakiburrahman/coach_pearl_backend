from rest_framework import status, serializers
from rest_framework.generics import GenericAPIView
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils.dateparse import parse_date

from apps.friends.services.friends import get_friends

from .models import Conversation, ConversationMessage, Call
from .serializers import (
    ConversationSerializer, 
    ConversationMessageSerializer, 
    SendMessageSerializer,
    CallSerializer
)
from apps.user.paginations import DefaultPagination
from apps.accounts.serializers import SimpleUserSerializer
from .services.chat import (
    get_conversations_for_user,
    get_conversation_detail,
    get_conversation_messages,
    get_direct_conversation_between,
    send_message_by_recipient_id,
    create_message,
    mark_conversation_as_seen,
    toggle_conversation_free_messaging,
)
from .services.call import get_call_history
from .services.presence import get_online_friends, get_online_friend_ids

User = get_user_model()


class MessageContentSerializer(serializers.Serializer):
    message = serializers.CharField(required=True, allow_blank=False)


class ToggleFreeMessagingSerializer(serializers.Serializer):
    is_free = serializers.BooleanField(required=False, allow_null=True, default=None)
    recipient_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class ConversationListView(GenericAPIView):
    """
    GET: List all conversations for the authenticated user, sorted by latest message or creation time.
    POST: Send a message to another user. Finds or creates a DIRECT conversation and saves the message.
    """
    permission_classes = [IsAuthenticated]
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return SendMessageSerializer
        return ConversationSerializer

    def get(self, request, *args, **kwargs):
        queryset = get_conversations_for_user(request.user)

        paginator = DefaultPagination()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = ConversationSerializer(page, many=True, context={'request': request})
            return paginator.get_paginated_response(serializer.data)

        serializer = ConversationSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)

    def post(self, request, *args, **kwargs):
        serializer = SendMessageSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        recipient_id = serializer.validated_data['recipient_id']
        message_text = serializer.validated_data['message']

        try:
            msg = send_message_by_recipient_id(request.user, recipient_id, message_text)
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        response_serializer = ConversationMessageSerializer(msg, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class MessageListView(GenericAPIView):
    """
    GET: Retrieve messages in a conversation (paginated, ordered by creation time descending).
    POST: Send a message inside an existing conversation.
    """
    permission_classes = [IsAuthenticated]
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return MessageContentSerializer
        return ConversationMessageSerializer

    def get(self, request, conversation_id, *args, **kwargs):
        try:
            queryset = get_conversation_messages(request.user, conversation_id)
        except PermissionDenied as e:
            return Response({"detail": str(e)}, status=status.HTTP_403_FORBIDDEN)

        paginator = DefaultPagination()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = ConversationMessageSerializer(page, many=True, context={'request': request})
            return paginator.get_paginated_response(serializer.data)

        serializer = ConversationMessageSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)

    def post(self, request, conversation_id, *args, **kwargs):
        serializer = MessageContentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message_text = serializer.validated_data['message']

        conversation = get_object_or_404(Conversation, id=conversation_id)
        try:
            msg = create_message(request.user, conversation, message_text)
        except PermissionDenied as e:
            return Response({"detail": str(e)}, status=status.HTTP_403_FORBIDDEN)

        response_serializer = ConversationMessageSerializer(msg, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class ConversationDetailView(GenericAPIView):
    """
    GET /api/v1/chat/conversations/<uuid:conversation_id>/
    Retrieve metadata for a single conversation (including is_free_for_seeker).
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ConversationSerializer

    def get(self, request, conversation_id, *args, **kwargs):
        try:
            conversation = get_conversation_detail(request.user, conversation_id)
        except PermissionDenied as e:
            return Response({"detail": str(e)}, status=status.HTTP_403_FORBIDDEN)
        serializer = self.get_serializer(conversation, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)


class ToggleConversationFreeView(GenericAPIView):
    """
    POST /api/v1/chat/conversations/<uuid:conversation_id>/toggle-free/
    POST /api/v1/chat/conversations/toggle-free/
    Allows a coach to toggle free replies for the seeker in this thread.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ToggleFreeMessagingSerializer

    def post(self, request, conversation_id=None, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            conversation = toggle_conversation_free_messaging(
                request.user,
                conversation_id=conversation_id,
                recipient_id=serializer.validated_data.get('recipient_id'),
                is_free=serializer.validated_data.get('is_free'),
            )
        except PermissionDenied as e:
            return Response({"detail": str(e)}, status=status.HTTP_403_FORBIDDEN)
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        out = ConversationSerializer(conversation, context={'request': request})
        return Response(out.data, status=status.HTTP_200_OK)


class MarkAsSeenView(APIView):
    """
    POST: Mark all incoming messages in a conversation as seen.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id, *args, **kwargs):
        try:
            updated_count = mark_conversation_as_seen(request.user, conversation_id)
        except PermissionDenied as e:
            return Response({"detail": str(e)}, status=status.HTTP_403_FORBIDDEN)

        return Response({
            "success": True,
            "marked_as_seen_count": updated_count
        }, status=status.HTTP_200_OK)


class CoachMessageCreditCheckView(APIView):
    """
    GET /api/v1/chat/conversations/credit-check/<uuid:recipient_id>/
    Checks whether a coach sending a message to `recipient_id` requires
    a cold-message credit or is free due to an existing chat / paid client service.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, recipient_id, *args, **kwargs):
        recipient = get_object_or_404(User, id=recipient_id)
        conversation = get_direct_conversation_between(request.user, recipient)
        from apps.coaches.services.credit import get_coach_message_eligibility
        eligibility = get_coach_message_eligibility(
            coach_user=request.user,
            recipient_user=recipient,
            conversation=conversation,
        )
        return Response({
            "recipient_id": str(recipient.id),
            "conversation_id": str(conversation.id) if conversation else None,
            **eligibility,
        }, status=status.HTTP_200_OK)


class CallHistoryView(GenericAPIView):
    """
    GET: Retrieve paginated list of calls (incoming & outgoing) for the authenticated user
    with support for filtering by role (user/coach), direction (incoming/outgoing/missed),
    status, type (audio/video), search query, date range, and ordering.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = CallSerializer

    VALID_FILTERS = ('all', 'incoming', 'outgoing', 'missed', 'coach', 'user')
    VALID_DIRECTIONS = ('incoming', 'outgoing', 'missed')
    VALID_ROLES = ('user', 'coach')
    VALID_STATUSES = tuple(c.lower() for c in Call.CallStatus.values)
    VALID_TYPES = tuple(c.lower() for c in Call.CallType.values)
    VALID_ORDERINGS = ('-started_at', 'started_at', '-created_at', 'created_at', '-duration', 'duration')

    def get(self, request, *args, **kwargs):
        filter_param = request.query_params.get('filter')
        direction = request.query_params.get('direction')
        role = request.query_params.get('role') or request.query_params.get('user_type')
        call_status = request.query_params.get('status')
        call_type = request.query_params.get('type') or request.query_params.get('call_type')
        search = request.query_params.get('search')
        date_from_raw = request.query_params.get('date_from') or request.query_params.get('start_date')
        date_to_raw = request.query_params.get('date_to') or request.query_params.get('end_date')
        ordering = request.query_params.get('ordering')

        # Handle unified 'filter' shortcut parameter
        if filter_param:
            filter_clean = filter_param.strip().lower()
            if filter_clean not in self.VALID_FILTERS:
                raise serializers.ValidationError({
                    "filter": f"Invalid filter. Must be one of: {', '.join(self.VALID_FILTERS)}."
                })
            if filter_clean in ('incoming', 'outgoing', 'missed') and not direction:
                direction = filter_clean
            elif filter_clean in ('coach', 'user') and not role:
                role = filter_clean

        # Validate direction
        if direction:
            direction_clean = direction.strip().lower()
            if direction_clean not in self.VALID_DIRECTIONS:
                raise serializers.ValidationError({
                    "direction": f"Invalid direction. Must be one of: {', '.join(self.VALID_DIRECTIONS)}."
                })
            direction = direction_clean

        # Validate role
        if role:
            role_clean = role.strip().lower()
            if role_clean not in self.VALID_ROLES:
                raise serializers.ValidationError({
                    "role": f"Invalid role. Must be one of: {', '.join(self.VALID_ROLES)}."
                })
            role = role_clean

        # Validate status
        if call_status:
            call_status_clean = call_status.strip().lower()
            if call_status_clean not in self.VALID_STATUSES:
                raise serializers.ValidationError({
                    "status": f"Invalid status. Must be one of: {', '.join(self.VALID_STATUSES)}."
                })
            call_status = call_status_clean

        # Validate type
        if call_type:
            call_type_clean = call_type.strip().lower()
            if call_type_clean not in self.VALID_TYPES:
                raise serializers.ValidationError({
                    "type": f"Invalid call type. Must be one of: {', '.join(self.VALID_TYPES)}."
                })
            call_type = call_type_clean

        # Validate ordering
        if ordering:
            ordering_clean = ordering.strip()
            if ordering_clean not in self.VALID_ORDERINGS:
                raise serializers.ValidationError({
                    "ordering": f"Invalid ordering. Must be one of: {', '.join(self.VALID_ORDERINGS)}."
                })
            ordering = ordering_clean

        # Validate dates
        date_from = None
        if date_from_raw:
            date_from = parse_date(date_from_raw.strip())
            if not date_from:
                raise serializers.ValidationError({
                    "start_date": "Invalid date format. Expected YYYY-MM-DD."
                })

        date_to = None
        if date_to_raw:
            date_to = parse_date(date_to_raw.strip())
            if not date_to:
                raise serializers.ValidationError({
                    "end_date": "Invalid date format. Expected YYYY-MM-DD."
                })

        queryset = get_call_history(
            user=request.user,
            role=role,
            direction=direction,
            status=call_status,
            call_type=call_type,
            search=search,
            date_from=date_from,
            date_to=date_to,
            ordering=ordering,
        )

        paginator = DefaultPagination()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = CallSerializer(page, many=True, context={'request': request})
            return paginator.get_paginated_response(serializer.data)

        serializer = CallSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)


class CallDetailView(GenericAPIView):
    """
    GET: Retrieve details of a specific call.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = CallSerializer

    def get(self, request, id, *args, **kwargs):
        call = get_object_or_404(
            Call.objects.select_related(
                'caller', 'receiver', 'conversation',
                'caller__profile', 'caller__coach_profile',
                'receiver__profile', 'receiver__coach_profile'
            ),
            id=id
        )
        if request.user.id not in [call.caller_id, call.receiver_id]:
            raise PermissionDenied("You do not have permission to view this call.")

        serializer = CallSerializer(call, context={'request': request})
        return Response(serializer.data)


class OnlineFriendsListView(GenericAPIView):
    """
    GET: Retrieve a list of online friends with profile info for the authenticated user.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = SimpleUserSerializer

    def get(self, request, *args, **kwargs):
        online_friends = get_online_friends(request.user)
        serializer = self.get_serializer(online_friends, many=True, context={'request': request})
        return Response({
            "online_friends": serializer.data
        }, status=status.HTTP_200_OK)

