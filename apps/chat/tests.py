from django.contrib.auth import get_user_model
from django.urls import reverse
from django.test import TransactionTestCase
from rest_framework.test import APITestCase
from rest_framework import status
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework_simplejwt.tokens import AccessToken

from .models import Conversation, ConversationParticipant, ConversationMessage, Call
from .services import call as call_service
from apps.user.models import UserProfile
from apps.coaches.models import CoachProfile

# Channels testing imports
from channels.testing import WebsocketCommunicator
from sb2.asgi import application

User = get_user_model()


class ChatAPITests(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(
            email="user1@example.com",
            password="password123",
            role="user"
        )
        self.profile1 = UserProfile.objects.create(user=self.user1, full_name="User One")

        self.user2 = User.objects.create_user(
            email="user2@example.com",
            password="password123",
            role="user"
        )
        self.profile2 = UserProfile.objects.create(user=self.user2, full_name="User Two")

        self.coach = User.objects.create_user(
            email="coach@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(user=self.coach, name="Coach Hero")

        self.list_create_url = reverse('conversation-list')

    def test_unauthenticated_cannot_access_chat(self):
        response = self.client.get(self.list_create_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_and_get_conversation_rest(self):
        self.client.force_authenticate(user=self.user1)

        payload = {
            "recipient_id": str(self.user2.id),
            "message": "Hello from user1"
        }
        response = self.client.post(self.list_create_url, payload)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["message"], "Hello from user1")
        self.assertEqual(response.data["sender"]["email"], "user1@example.com")

        conversation_id = response.data["conversation"]

        response = self.client.get(self.list_create_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(str(response.data["results"][0]["id"]), str(conversation_id))

        message_url = reverse('message-list', kwargs={"conversation_id": conversation_id})
        response = self.client.get(message_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["message"], "Hello from user1")

    def test_send_message_in_existing_conversation(self):
        conv = Conversation.objects.create(type="DIRECT")
        ConversationParticipant.objects.create(conversation=conv, user=self.user1)
        ConversationParticipant.objects.create(conversation=conv, user=self.user2)

        self.client.force_authenticate(user=self.user1)
        message_url = reverse('message-list', kwargs={"conversation_id": str(conv.id)})

        payload = {"message": "Second message"}
        response = self.client.post(message_url, payload)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["message"], "Second message")

    def test_mark_as_seen(self):
        conv = Conversation.objects.create(type="DIRECT")
        ConversationParticipant.objects.create(conversation=conv, user=self.user1)
        ConversationParticipant.objects.create(conversation=conv, user=self.user2)

        msg = ConversationMessage.objects.create(
            conversation=conv,
            sender=self.user2,
            message="Unseen message",
            message_type="TEXT"
        )
        self.assertFalse(msg.is_seen)

        self.client.force_authenticate(user=self.user1)
        seen_url = reverse('mark-as-seen', kwargs={"conversation_id": str(conv.id)})
        response = self.client.post(seen_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["marked_as_seen_count"], 1)

        msg.refresh_from_db()
        self.assertTrue(msg.is_seen)

    def test_blocked_user_cannot_start_conversation(self):
        from apps.friends.services.friends import block_user
        block_user(self.user1, self.user2)

        self.client.force_authenticate(user=self.user1)
        response = self.client.post(self.list_create_url, {
            "recipient_id": str(self.user2.id),
            "message": "Blocked message"
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.user2)
        response = self.client.post(self.list_create_url, {
            "recipient_id": str(self.user1.id),
            "message": "Blocked message reverse"
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class CallServiceTests(APITestCase):
    def setUp(self):
        self.caller = User.objects.create_user(
            email="caller@example.com",
            password="password123",
            role="user"
        )
        UserProfile.objects.create(user=self.caller, full_name="Caller User")

        self.receiver = User.objects.create_user(
            email="receiver@example.com",
            password="password123",
            role="coach"
        )
        CoachProfile.objects.create(user=self.receiver, name="Coach Receiver")

    def test_initiate_call_success(self):
        call = call_service.initiate_call(
            caller=self.caller,
            receiver_id=self.receiver.id,
            call_type="AUDIO"
        )
        self.assertIsNotNone(call)
        self.assertEqual(call.caller, self.caller)
        self.assertEqual(call.receiver, self.receiver)
        self.assertEqual(call.status, Call.CallStatus.RINGING)
        self.assertEqual(call.type, Call.CallType.AUDIO)
        self.assertTrue(call.channel_name.startswith("call_"))

    def test_initiate_call_self_fails(self):
        with self.assertRaises(ValidationError):
            call_service.initiate_call(
                caller=self.caller,
                receiver_id=self.caller.id
            )

    def test_initiate_call_blocked_fails(self):
        from apps.friends.services.friends import block_user
        block_user(self.caller, self.receiver)
        with self.assertRaises(ValidationError):
            call_service.initiate_call(
                caller=self.caller,
                receiver_id=self.receiver.id,
                call_type="AUDIO"
            )

    def test_initiate_call_busy_fails(self):
        call_service.initiate_call(
            caller=self.caller,
            receiver_id=self.receiver.id
        )

        third_user = User.objects.create_user(
            email="user3@example.com",
            password="password123"
        )
        with self.assertRaises(ValidationError):
            call_service.initiate_call(
                caller=third_user,
                receiver_id=self.receiver.id
            )

    def test_accept_call_success(self):
        call = call_service.initiate_call(
            caller=self.caller,
            receiver_id=self.receiver.id,
            call_type="VIDEO"
        )
        accepted_call = call_service.accept_call(
            user=self.receiver,
            call_id=call.id
        )
        self.assertEqual(accepted_call.status, Call.CallStatus.ACCEPTED)

    def test_accept_call_by_caller_fails(self):
        call = call_service.initiate_call(
            caller=self.caller,
            receiver_id=self.receiver.id
        )
        with self.assertRaises(PermissionDenied):
            call_service.accept_call(
                user=self.caller,
                call_id=call.id
            )

    def test_reject_call_success(self):
        call = call_service.initiate_call(
            caller=self.caller,
            receiver_id=self.receiver.id
        )
        rejected_call = call_service.reject_call(
            user=self.receiver,
            call_id=call.id,
            reason="busy"
        )
        self.assertEqual(rejected_call.status, Call.CallStatus.DECLINED)
        self.assertIsNotNone(rejected_call.ended_at)

    def test_cancel_call_success(self):
        call = call_service.initiate_call(
            caller=self.caller,
            receiver_id=self.receiver.id
        )
        cancelled_call = call_service.cancel_call(
            user=self.caller,
            call_id=call.id
        )
        self.assertEqual(cancelled_call.status, Call.CallStatus.CANCELLED)
        self.assertIsNotNone(cancelled_call.ended_at)

    def test_end_call_success(self):
        call = call_service.initiate_call(
            caller=self.caller,
            receiver_id=self.receiver.id
        )
        call_service.accept_call(user=self.receiver, call_id=call.id)
        ended_call = call_service.end_call(user=self.caller, call_id=call.id)
        self.assertEqual(ended_call.status, Call.CallStatus.COMPLETED)
        self.assertIsNotNone(ended_call.ended_at)

    def test_mark_call_missed_success(self):
        call = call_service.initiate_call(
            caller=self.caller,
            receiver_id=self.receiver.id
        )
        missed_call = call_service.mark_call_missed(user=self.receiver, call_id=call.id)
        self.assertEqual(missed_call.status, Call.CallStatus.MISSED)
        self.assertIsNotNone(missed_call.ended_at)

    def test_get_call_history(self):
        call = call_service.initiate_call(
            caller=self.caller,
            receiver_id=self.receiver.id
        )
        history_caller = call_service.get_call_history(self.caller)
        self.assertEqual(history_caller.count(), 1)
        history_receiver = call_service.get_call_history(self.receiver)
        self.assertEqual(history_receiver.count(), 1)


class CallRESTAPITests(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(
            email="rest1@example.com",
            password="password123",
            role="user"
        )
        UserProfile.objects.create(user=self.user1, full_name="REST User 1")

        self.user2 = User.objects.create_user(
            email="rest2@example.com",
            password="password123",
            role="coach"
        )
        CoachProfile.objects.create(user=self.user2, name="Coach REST 2")

        self.call = call_service.initiate_call(
            caller=self.user1,
            receiver_id=self.user2.id,
            call_type="AUDIO"
        )

    def test_get_call_history(self):
        self.client.force_authenticate(user=self.user1)
        url = reverse('call-history')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(str(response.data["results"][0]["id"]), str(self.call.id))
        self.assertEqual(response.data["results"][0]["direction"], "outgoing")

    def test_call_history_direction_for_receiver(self):
        self.client.force_authenticate(user=self.user2)
        url = reverse('call-history')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["results"][0]["direction"], "incoming")

    def test_call_history_filter_by_role(self):
        # End self.call first so users are no longer marked busy
        call_service.accept_call(user=self.user2, call_id=self.call.id)
        call_service.end_call(user=self.user1, call_id=self.call.id)

        # Create a regular user and initiate a call from user3 to user1
        user3 = User.objects.create_user(
            email="rest3@example.com",
            password="password123",
            role="user"
        )
        UserProfile.objects.create(user=user3, full_name="REST User 3")
        call_user = call_service.initiate_call(
            caller=user3,
            receiver_id=self.user1.id,
            call_type="AUDIO"
        )

        self.client.force_authenticate(user=self.user1)
        url = reverse('call-history')

        # Filter role=coach should only return calls with user2
        resp_coach = self.client.get(url, {'role': 'coach'})
        self.assertEqual(resp_coach.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_coach.data['results']), 1)
        self.assertEqual(str(resp_coach.data['results'][0]['id']), str(self.call.id))

        # Filter role=user should only return call with user3
        resp_user = self.client.get(url, {'role': 'user'})
        self.assertEqual(resp_user.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_user.data['results']), 1)
        self.assertEqual(str(resp_user.data['results'][0]['id']), str(call_user.id))

    def test_call_history_filter_by_direction_and_missed(self):
        # End self.call (outgoing from user1 to user2)
        call_service.accept_call(user=self.user2, call_id=self.call.id)
        call_service.end_call(user=self.user1, call_id=self.call.id)

        # Create an incoming call to user1 that is answered/completed
        call_incoming = call_service.initiate_call(
            caller=self.user2,
            receiver_id=self.user1.id,
            call_type="VIDEO"
        )
        call_service.accept_call(user=self.user1, call_id=call_incoming.id)
        call_service.end_call(user=self.user1, call_id=call_incoming.id)

        # Create another incoming call to user1 that was missed
        user3 = User.objects.create_user(
            email="rest3@example.com",
            password="password123",
            role="user"
        )
        UserProfile.objects.create(user=user3, full_name="REST User 3")
        call_missed = call_service.initiate_call(
            caller=user3,
            receiver_id=self.user1.id,
            call_type="AUDIO"
        )
        call_service.mark_call_missed(user=self.user1, call_id=call_missed.id)

        self.client.force_authenticate(user=self.user1)
        url = reverse('call-history')

        # Direction: outgoing
        resp_out = self.client.get(url, {'direction': 'outgoing'})
        self.assertEqual(resp_out.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_out.data['results']), 1)
        self.assertEqual(str(resp_out.data['results'][0]['id']), str(self.call.id))

        # Direction: incoming (both completed and missed)
        resp_in = self.client.get(url, {'direction': 'incoming'})
        self.assertEqual(resp_in.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_in.data['results']), 2)

        # Direction: missed
        resp_missed = self.client.get(url, {'direction': 'missed'})
        self.assertEqual(resp_missed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_missed.data['results']), 1)
        self.assertEqual(str(resp_missed.data['results'][0]['id']), str(call_missed.id))

        # Status: missed
        resp_stat_missed = self.client.get(url, {'status': 'missed'})
        self.assertEqual(resp_stat_missed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_stat_missed.data['results']), 1)
        self.assertEqual(str(resp_stat_missed.data['results'][0]['id']), str(call_missed.id))

        # Status: completed
        resp_stat_comp = self.client.get(url, {'status': 'completed'})
        self.assertEqual(resp_stat_comp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_stat_comp.data['results']), 2)

        # Type: video
        resp_type_vid = self.client.get(url, {'type': 'video'})
        self.assertEqual(resp_type_vid.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_type_vid.data['results']), 1)
        self.assertEqual(str(resp_type_vid.data['results'][0]['id']), str(call_incoming.id))

        # Type: audio
        resp_type_aud = self.client.get(url, {'type': 'audio'})
        self.assertEqual(resp_type_aud.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_type_aud.data['results']), 2)

        # Shortcut filter: filter=missed
        resp_f_missed = self.client.get(url, {'filter': 'missed'})
        self.assertEqual(resp_f_missed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_f_missed.data['results']), 1)
        self.assertEqual(str(resp_f_missed.data['results'][0]['id']), str(call_missed.id))

        # Shortcut filter: filter=coach
        resp_f_coach = self.client.get(url, {'filter': 'coach'})
        self.assertEqual(resp_f_coach.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_f_coach.data['results']), 2)

        # Search: counterpart name "User 3"
        resp_search = self.client.get(url, {'search': 'User 3'})
        self.assertEqual(resp_search.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_search.data['results']), 1)
        self.assertEqual(str(resp_search.data['results'][0]['id']), str(call_missed.id))

    def test_invalid_filter_parameters(self):
        self.client.force_authenticate(user=self.user1)
        url = reverse('call-history')

        # Invalid direction
        resp = self.client.get(url, {'direction': 'unknown_dir'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("direction", resp.data)

        # Invalid role
        resp = self.client.get(url, {'role': 'invalid_role'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("role", resp.data)

        # Invalid status
        resp = self.client.get(url, {'status': 'nonexistent'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", resp.data)

        # Invalid type
        resp = self.client.get(url, {'type': 'hologram'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("type", resp.data)

        # Invalid start_date
        resp = self.client.get(url, {'start_date': 'invalid-date'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("start_date", resp.data)

    def test_get_call_detail(self):
        self.client.force_authenticate(user=self.user1)
        url = reverse('call-detail', kwargs={"id": self.call.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(str(response.data["id"]), str(self.call.id))
        self.assertEqual(response.data["caller"]["email"], "rest1@example.com")
        self.assertEqual(response.data["receiver"]["email"], "rest2@example.com")

    def test_unauthorized_user_cannot_access_call_detail(self):
        user3 = User.objects.create_user(
            email="rest3@example.com",
            password="password123",
            role="user"
        )
        self.client.force_authenticate(user=user3)
        url = reverse('call-detail', kwargs={"id": self.call.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class ChatWebSocketTests(TransactionTestCase):
    async def test_websocket_connection_and_chat(self):
        user1 = await User.objects.acreate(
            email="ws1@example.com",
            password="password123",
            role="user"
        )
        await UserProfile.objects.acreate(user=user1, full_name="WS User One")

        user2 = await User.objects.acreate(
            email="ws2@example.com",
            password="password123",
            role="user"
        )
        await UserProfile.objects.acreate(user=user2, full_name="WS User Two")

        token1 = AccessToken.for_user(user1)

        communicator = WebsocketCommunicator(application, f"ws/chat/?token={str(token1)}")
        connected, _ = await communicator.connect()
        self.assertTrue(connected)

        # First message received is 'connected' event
        init_msg = await communicator.receive_json_from()
        self.assertEqual(init_msg.get("event"), "connected")

        # Send a message over websocket to user2
        await communicator.send_json_to({
            "command": "send_message",
            "recipient_id": str(user2.id),
            "message": "Websocket message"
        })

        response = await communicator.receive_json_from()
        self.assertEqual(response["message"], "Websocket message")
        self.assertEqual(response["sender"]["id"], str(user1.id))

        await communicator.disconnect()

    async def test_websocket_connection_anonymous_fails(self):
        communicator = WebsocketCommunicator(application, "ws/chat/")
        connected, _ = await communicator.connect()
        self.assertFalse(connected)


class CallWebSocketTests(TransactionTestCase):
    async def test_websocket_call_initiate_accept_and_end(self):
        caller = await User.objects.acreate(
            email="wscaller@example.com",
            password="password123",
            role="user"
        )
        await UserProfile.objects.acreate(user=caller, full_name="WS Caller")

        receiver = await User.objects.acreate(
            email="wsreceiver@example.com",
            password="password123",
            role="coach"
        )
        await CoachProfile.objects.acreate(user=receiver, name="WS Coach Receiver")

        token_caller = AccessToken.for_user(caller)
        token_receiver = AccessToken.for_user(receiver)

        # 1. Connect caller
        comm_caller = WebsocketCommunicator(application, f"ws/call/?token={str(token_caller)}")
        conn1, _ = await comm_caller.connect()
        self.assertTrue(conn1)
        init_caller = await comm_caller.receive_json_from()
        self.assertEqual(init_caller["event"], "connected")

        # 2. Connect receiver
        comm_receiver = WebsocketCommunicator(application, f"ws/call/?token={str(token_receiver)}")
        conn2, _ = await comm_receiver.connect()
        self.assertTrue(conn2)
        init_receiver = await comm_receiver.receive_json_from()
        self.assertEqual(init_receiver["event"], "connected")

        # 3. Caller initiates call
        await comm_caller.send_json_to({
            "event": "call:start",
            "data": {
                "receiver_id": str(receiver.id),
                "type": "VIDEO"
            }
        })

        # Caller receives call:initiated
        caller_initiated = await comm_caller.receive_json_from()
        self.assertEqual(caller_initiated["event"], "call:initiated")
        call_id = caller_initiated["data"]["call_id"]
        self.assertEqual(caller_initiated["data"]["type"], "VIDEO")

        # Receiver receives call:incoming
        receiver_incoming = await comm_receiver.receive_json_from()
        self.assertEqual(receiver_incoming["event"], "call:incoming")
        self.assertEqual(receiver_incoming["data"]["call_id"], call_id)
        self.assertEqual(receiver_incoming["data"]["caller"]["email"], "wscaller@example.com")

        # 4. Receiver accepts call
        await comm_receiver.send_json_to({
            "event": "call:accept",
            "data": {
                "call_id": call_id
            }
        })

        # Receiver receives call:accepted with Agora tokens
        receiver_accepted = await comm_receiver.receive_json_from()
        self.assertEqual(receiver_accepted["event"], "call:accepted")
        self.assertEqual(receiver_accepted["data"]["call_id"], call_id)
        self.assertIn("token", receiver_accepted["data"])
        self.assertIn("channel_name", receiver_accepted["data"])
        self.assertIn("uid", receiver_accepted["data"])

        # Caller receives call:accepted with Agora tokens
        caller_accepted = await comm_caller.receive_json_from()
        self.assertEqual(caller_accepted["event"], "call:accepted")
        self.assertEqual(caller_accepted["data"]["call_id"], call_id)
        self.assertIn("token", caller_accepted["data"])
        self.assertIn("channel_name", caller_accepted["data"])
        self.assertIn("uid", caller_accepted["data"])

        # 5. Caller ends call
        await comm_caller.send_json_to({
            "event": "call:end",
            "data": {
                "call_id": call_id
            }
        })

        caller_ended = await comm_caller.receive_json_from()
        self.assertEqual(caller_ended["event"], "call:ended")
        self.assertEqual(caller_ended["data"]["status"], "COMPLETED")

        receiver_ended = await comm_receiver.receive_json_from()
        self.assertEqual(receiver_ended["event"], "call:ended")
        self.assertEqual(receiver_ended["data"]["status"], "COMPLETED")

        await comm_caller.disconnect()
        await comm_receiver.disconnect()

    async def test_websocket_call_reject_flow(self):
        caller = await User.objects.acreate(
            email="rejcaller@example.com",
            password="password123",
            role="user"
        )
        receiver = await User.objects.acreate(
            email="rejreceiver@example.com",
            password="password123",
            role="user"
        )

        token_caller = AccessToken.for_user(caller)
        token_receiver = AccessToken.for_user(receiver)

        comm_caller = WebsocketCommunicator(application, f"ws/call/?token={str(token_caller)}")
        await comm_caller.connect()
        await comm_caller.receive_json_from()  # connected

        comm_receiver = WebsocketCommunicator(application, f"ws/call/?token={str(token_receiver)}")
        await comm_receiver.connect()
        await comm_receiver.receive_json_from()  # connected

        # Caller initiates call
        await comm_caller.send_json_to({
            "command": "call:start",
            "data": {"receiver_id": str(receiver.id)}
        })

        caller_init = await comm_caller.receive_json_from()
        call_id = caller_init["data"]["call_id"]
        await comm_receiver.receive_json_from()  # incoming

        # Receiver rejects call
        await comm_receiver.send_json_to({
            "command": "call:reject",
            "data": {"call_id": call_id, "reason": "busy"}
        })

        caller_rej = await comm_caller.receive_json_from()
        self.assertEqual(caller_rej["event"], "call:rejected")
        self.assertEqual(caller_rej["data"]["status"], "DECLINED")

        receiver_rej = await comm_receiver.receive_json_from()
        self.assertEqual(receiver_rej["event"], "call:rejected")

        await comm_caller.disconnect()
        await comm_receiver.disconnect()

    async def test_websocket_call_cancel_flow(self):
        caller = await User.objects.acreate(
            email="cancaller@example.com",
            password="password123",
            role="user"
        )
        receiver = await User.objects.acreate(
            email="canreceiver@example.com",
            password="password123",
            role="user"
        )

        token_caller = AccessToken.for_user(caller)
        token_receiver = AccessToken.for_user(receiver)

        comm_caller = WebsocketCommunicator(application, f"ws/connect/?token={str(token_caller)}")
        await comm_caller.connect()
        await comm_caller.receive_json_from()  # connected

        comm_receiver = WebsocketCommunicator(application, f"ws/connect/?token={str(token_receiver)}")
        await comm_receiver.connect()
        await comm_receiver.receive_json_from()  # connected

        # Caller initiates call
        await comm_caller.send_json_to({
            "event": "call:start",
            "data": {"receiver_id": str(receiver.id)}
        })

        caller_init = await comm_caller.receive_json_from()
        call_id = caller_init["data"]["call_id"]
        await comm_receiver.receive_json_from()  # incoming

        # Caller cancels call
        await comm_caller.send_json_to({
            "event": "call:cancel",
            "data": {"call_id": call_id}
        })

        receiver_cancel = await comm_receiver.receive_json_from()
        self.assertEqual(receiver_cancel["event"], "call:cancelled")
        self.assertEqual(receiver_cancel["data"]["status"], "CANCELLED")

        caller_cancel = await comm_caller.receive_json_from()
        self.assertEqual(caller_cancel["event"], "call:cancelled")

        await comm_caller.disconnect()
        await comm_receiver.disconnect()

    async def test_websocket_heartbeat_and_presence(self):
        user = await User.objects.acreate(
            email="heartbeat_user@example.com",
            password="password123",
            role="user"
        )
        token = AccessToken.for_user(user)

        communicator = WebsocketCommunicator(application, f"ws/connect/?token={str(token)}")
        connected, _ = await communicator.connect()
        self.assertTrue(connected)
        await communicator.receive_json_from()  # connected event

        # Send heartbeat
        await communicator.send_json_to({
            "action": "heartbeat"
        })

        ack = await communicator.receive_json_from()
        self.assertEqual(ack["event"], "heartbeat_ack")
        self.assertEqual(ack["data"]["status"], "ok")

        await communicator.disconnect()


from django.core.cache import cache
from apps.friends.models import Friendship
from apps.chat.services.presence import (
    mark_user_online,
    mark_user_offline,
    refresh_user_heartbeat,
    get_online_friend_ids
)

class OnlineFriendsRESTAPITests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="main_user@example.com",
            password="password123",
            role="user"
        )
        self.friend1 = User.objects.create_user(
            email="friend1@example.com",
            password="password123",
            role="user"
        )
        self.friend1_profile = UserProfile.objects.create(
            user=self.friend1,
            full_name="Friend One",
            avatar="https://example.com/avatar1.png",
            bio="Bio 1"
        )
        self.friend2 = User.objects.create_user(
            email="friend2@example.com",
            password="password123",
            role="coach"
        )
        self.friend2_profile = CoachProfile.objects.create(
            user=self.friend2,
            name="Coach Two",
            avatar="https://example.com/coach2.png",
            bio="Coach Bio 2"
        )
        self.non_friend = User.objects.create_user(
            email="non_friend@example.com",
            password="password123",
            role="user"
        )

        # Establish friendships
        Friendship.objects.create(
            sender=self.user,
            receiver=self.friend1,
            status=Friendship.FriendshipStatus.ACCEPTED
        )
        Friendship.objects.create(
            sender=self.friend2,
            receiver=self.user,
            status=Friendship.FriendshipStatus.ACCEPTED
        )

        self.url = reverse('online-friends')

    def test_get_online_friends_authenticated(self):
        self.client.force_authenticate(user=self.user)

        # When no friends are online
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["online_friends"], [])

        # Set friend1, friend2, and non_friend online in cache
        cache.set(f"presence:user:{self.friend1.id}", True, timeout=60)
        cache.set(f"presence:user:{self.friend2.id}", True, timeout=60)
        cache.set(f"presence:user:{self.non_friend.id}", True, timeout=60)

        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["online_friends"]), 2)

        # Check friend1 (user)
        friend1_data = next(f for f in response.data["online_friends"] if f["id"] == str(self.friend1.id))
        self.assertEqual(friend1_data["email"], "friend1@example.com")
        self.assertEqual(friend1_data["role"], "user")
        self.assertEqual(friend1_data["profile_data"]["full_name"], "Friend One")
        self.assertEqual(friend1_data["profile_data"]["avatar"], "https://example.com/avatar1.png")
        self.assertEqual(friend1_data["profile_data"]["bio"], "Bio 1")

        # Check friend2 (coach)
        friend2_data = next(f for f in response.data["online_friends"] if f["id"] == str(self.friend2.id))
        self.assertEqual(friend2_data["email"], "friend2@example.com")
        self.assertEqual(friend2_data["role"], "coach")
        self.assertEqual(friend2_data["profile_data"]["full_name"], "Coach Two")
        self.assertEqual(friend2_data["profile_data"]["avatar"], "https://example.com/coach2.png")
        self.assertEqual(friend2_data["profile_data"]["bio"], "Coach Bio 2")

    def test_get_online_friends_unauthorized(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class PresenceServiceTests(TransactionTestCase):
    def setUp(self):
        cache.clear()

    async def test_mark_online_and_offline_multi_connection(self):
        user = await User.objects.acreate(
            email="presence_test@example.com",
            password="password123",
            role="user"
        )

        # Connect Tab 1
        await mark_user_online(user.id, channel_name="channel_tab1")
        self.assertTrue(await cache.aget(f"presence:user:{user.id}"))
        
        await user.arefresh_from_db()
        self.assertTrue(user.is_online)

        # Connect Tab 2
        await mark_user_online(user.id, channel_name="channel_tab2")
        self.assertTrue(await cache.aget(f"presence:user:{user.id}"))

        # Disconnect Tab 1 (Tab 2 still open)
        still_online = not await mark_user_offline(user.id, channel_name="channel_tab1")
        self.assertTrue(still_online)
        # Should still be marked online because Tab 2 is open
        self.assertTrue(await cache.aget(f"presence:user:{user.id}"))

        # Disconnect Tab 2
        disconnected_fully = await mark_user_offline(user.id, channel_name="channel_tab2")
        self.assertTrue(disconnected_fully)
        # Now offline
        self.assertIsNone(await cache.aget(f"presence:user:{user.id}"))
        await user.arefresh_from_db()
        self.assertFalse(user.is_online)
        self.assertIsNotNone(user.last_online)


class CoachPaidClientMessagingTests(APITestCase):
    def setUp(self):
        from decimal import Decimal
        self.coach_user = User.objects.create_user(
            email="coach_builder@example.com",
            password="Password@123",
            role=User.Roles.COACH,
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Demo",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED,
            per_text_rate=Decimal("1.50"),
        )

        self.bob = User.objects.create_user(
            email="bob_builder@example.com",
            password="Password@123",
            role=User.Roles.USER,
        )
        UserProfile.objects.create(user=self.bob, full_name="Bob the Builder")

        self.caller_client = User.objects.create_user(
            email="call_client@example.com",
            password="Password@123",
            role=User.Roles.USER,
        )
        UserProfile.objects.create(user=self.caller_client, full_name="Call Client")

        self.stranger = User.objects.create_user(
            email="stranger_user@example.com",
            password="Password@123",
            role=User.Roles.USER,
        )
        UserProfile.objects.create(user=self.stranger, full_name="Random Stranger")

        self.conversations_url = reverse('conversation-list')

    def test_booked_session_unlocks_free_coach_messaging_with_zero_credits(self):
        import datetime
        from decimal import Decimal
        from django.utils import timezone
        from apps.coaches.models import Service, Schedule, BookingSession, CoachColdMessageCredit
        from apps.finance.models import ServicePayment
        from apps.finance.services.webhooks import process_mock_payment_webhook

        service = Service.objects.create(
            coach=self.coach_profile,
            title="Strategy Session",
            duration=45,
            price=Decimal("75.00"),
        )
        schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Strategy Session with Bob",
            start_time=timezone.now() + datetime.timedelta(days=1),
            end_time=timezone.now() + datetime.timedelta(days=1, minutes=45),
        )
        booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.bob,
            service=service,
            schedule=schedule,
            status='PENDING',
        )
        ServicePayment.objects.create(
            booking=booking,
            user=self.bob,
            coach=self.coach_profile,
            amount=Decimal("75.00"),
            commission_rate=Decimal("10.00"),
            platform_fee=Decimal("7.50"),
            net_amount=Decimal("67.50"),
            currency="USD",
            payment_method="stripe",
            transaction_id="cs_demo_bob_001",
            status="PENDING",
        )

        # Confirm booking via webhook -> marks CONFIRMED & auto-creates DIRECT conversation
        process_mock_payment_webhook("cs_demo_bob_001", "SUCCEEDED")
        booking.refresh_from_db()
        self.assertEqual(booking.status, "CONFIRMED")

        # Coach has 0 cold credits
        CoachColdMessageCredit.objects.get_or_create(coach=self.coach_profile, defaults={"balance": 0})
        self.client.force_authenticate(user=self.coach_user)

        # Upcoming sessions returns client's user_id for direct message button
        upcoming_resp = self.client.get(reverse('upcoming-sessions'))
        self.assertEqual(upcoming_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(upcoming_resp.data['results'][0]['user_id'], str(self.bob.id))

        # Credit check confirms free client messaging
        check_resp = self.client.get(
            reverse('conversation-credit-check', kwargs={'recipient_id': self.bob.id})
        )
        self.assertEqual(check_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(check_resp.data['is_paid_client'])
        self.assertFalse(check_resp.data['requires_cold_credit'])
        self.assertIsNotNone(check_resp.data['conversation_id'])

        # Coach sends first message to Bob without spending any credits
        send_resp = self.client.post(self.conversations_url, {
            "recipient_id": str(self.bob.id),
            "message": "Hi Bob, can we move tomorrow's session by 30 minutes?",
        })
        self.assertEqual(send_resp.status_code, status.HTTP_201_CREATED)
        credit_wallet = CoachColdMessageCredit.objects.get(coach=self.coach_profile)
        self.assertEqual(credit_wallet.balance, 0)

    def test_completed_call_unlocks_free_coach_messaging_with_zero_credits(self):
        from apps.coaches.models import CoachColdMessageCredit
        conv = Conversation.objects.create(type="DIRECT")
        ConversationParticipant.objects.create(conversation=conv, user=self.caller_client)
        ConversationParticipant.objects.create(conversation=conv, user=self.coach_user)
        Call.objects.create(
            conversation=conv,
            caller=self.caller_client,
            receiver=self.coach_user,
            type=Call.CallType.AUDIO,
            status=Call.CallStatus.COMPLETED,
            duration_seconds=180,
        )

        self.client.force_authenticate(user=self.coach_user)
        check_resp = self.client.get(
            reverse('conversation-credit-check', kwargs={'recipient_id': self.caller_client.id})
        )
        self.assertEqual(check_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(check_resp.data['is_paid_client'])
        self.assertFalse(check_resp.data['requires_cold_credit'])

        msg_resp = self.client.post(self.conversations_url, {
            "recipient_id": str(self.caller_client.id),
            "message": "Thanks for the call! Here is your follow-up note.",
        })
        self.assertEqual(msg_resp.status_code, status.HTTP_201_CREATED)
        credit_wallet = CoachColdMessageCredit.objects.get(coach=self.coach_profile)
        self.assertEqual(credit_wallet.balance, 0)

    def test_unconnected_stranger_requires_cold_credit_and_user_still_pays(self):
        from apps.coaches.models import CoachColdMessageCredit, ColdMessageCreditTransaction
        from apps.coaches.services.credit import add_cold_message_credits

        self.client.force_authenticate(user=self.coach_user)
        check_resp = self.client.get(
            reverse('conversation-credit-check', kwargs={'recipient_id': self.stranger.id})
        )
        self.assertEqual(check_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(check_resp.data['is_paid_client'])
        self.assertTrue(check_resp.data['requires_cold_credit'])

        # 0 credits -> blocked from cold-messaging stranger
        blocked_resp = self.client.post(self.conversations_url, {
            "recipient_id": str(self.stranger.id),
            "message": "Hello stranger!",
        })
        self.assertEqual(blocked_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Grant 2 credits -> 1st message uses 1 credit, 2nd message in thread is free
        add_cold_message_credits(
            coach_profile=self.coach_profile,
            amount=2,
            transaction_type=ColdMessageCreditTransaction.TransactionType.MANUAL_PURCHASE,
        )
        first_resp = self.client.post(self.conversations_url, {
            "recipient_id": str(self.stranger.id),
            "message": "Hi there!",
        })
        self.assertEqual(first_resp.status_code, status.HTTP_201_CREATED)
        wallet = CoachColdMessageCredit.objects.get(coach=self.coach_profile)
        self.assertEqual(wallet.balance, 1)

        second_resp = self.client.post(self.conversations_url, {
            "recipient_id": str(self.stranger.id),
            "message": "Second outreach message before user replies",
        })
        self.assertEqual(second_resp.status_code, status.HTTP_201_CREATED)
        wallet.refresh_from_db()
        # Thread is not active until the user responds or interacts, so 2nd outreach costs 1 credit.
        self.assertEqual(wallet.balance, 0)

        # User -> Coach STILL enforces pay-per-text (cannot send free without card)
        self.client.force_authenticate(user=self.stranger)
        user_send_resp = self.client.post(self.conversations_url, {
            "recipient_id": str(self.coach_user.id),
            "message": "Replying as user",
        })
        self.assertEqual(user_send_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_coach_can_toggle_free_messaging_and_restore_paid_counter(self):
        from decimal import Decimal
        from apps.finance.models import TextMessageUsage

        # Ensure coach has non-zero per_text_rate
        self.coach_profile.per_text_rate = Decimal("2.50")
        self.coach_profile.save(update_fields=["per_text_rate"])

        # Seeker cannot toggle free mode directly (even before a thread exists)
        self.client.force_authenticate(user=self.caller_client)
        forbidden_res = self.client.post(
            reverse('conversation-toggle-free-by-recipient'),
            {"recipient_id": str(self.coach_user.id)},
            format='json',
        )
        self.assertEqual(forbidden_res.status_code, status.HTTP_403_FORBIDDEN)

        # Coach activates Free mode for a paid client thread
        self.client.force_authenticate(user=self.coach_user)
        on_res = self.client.post(
            reverse('conversation-toggle-free-by-recipient'),
            {"recipient_id": str(self.caller_client.id)},
            format='json',
        )
        self.assertEqual(on_res.status_code, status.HTTP_200_OK)
        self.assertTrue(on_res.data['is_free_for_seeker'])
        conv_id = on_res.data['id']

        # GET conversation detail works and exposes is_free_for_seeker
        detail_res = self.client.get(
            reverse('conversation-detail', kwargs={'conversation_id': conv_id})
        )
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertTrue(detail_res.data['is_free_for_seeker'])

        # Seeker replies for free without TextAuthorization (1st free message)
        self.client.force_authenticate(user=self.caller_client)
        free_msg_res = self.client.post(
            reverse('message-list', kwargs={'conversation_id': conv_id}),
            {"message": "Yes, tomorrow at 4pm works for rescheduling!"},
            format='json',
        )
        self.assertEqual(free_msg_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(TextMessageUsage.objects.filter(coach=self.coach_profile).count(), 0)

        # Free mode automatically resets to paid after 1 seeker message
        after_first_detail = self.client.get(
            reverse('conversation-detail', kwargs={'conversation_id': conv_id})
        )
        self.assertEqual(after_first_detail.status_code, status.HTTP_200_OK)
        self.assertFalse(after_first_detail.data['is_free_for_seeker'])

        # Seeker's 2nd message is back on paid counter -> blocked without text authorization
        paid_msg_res = self.client.post(
            reverse('message-list', kwargs={'conversation_id': conv_id}),
            {"message": "This second message requires payment again"},
            format='json',
        )
        self.assertEqual(paid_msg_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Coach activates Free mode again -> seeker gets 1 more free message, then paid again
        self.client.force_authenticate(user=self.coach_user)
        re_on_res = self.client.post(
            reverse('conversation-toggle-free', kwargs={'conversation_id': conv_id}),
            {},
            format='json',
        )
        self.assertEqual(re_on_res.status_code, status.HTTP_200_OK)
        self.assertTrue(re_on_res.data['is_free_for_seeker'])

        # Coach sending a reply does not consume the seeker's 1-message free pass
        coach_reply_res = self.client.post(
            reverse('message-list', kwargs={'conversation_id': conv_id}),
            {"message": "Go ahead and send your update."},
            format='json',
        )
        self.assertEqual(coach_reply_res.status_code, status.HTTP_201_CREATED)

        self.client.force_authenticate(user=self.caller_client)
        second_free_res = self.client.post(
            reverse('message-list', kwargs={'conversation_id': conv_id}),
            {"message": "Thanks, here is my single free reply!"},
            format='json',
        )
        self.assertEqual(second_free_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(TextMessageUsage.objects.filter(coach=self.coach_profile).count(), 0)

        # Immediately paid again on the next message
        blocked_again_res = self.client.post(
            reverse('message-list', kwargs={'conversation_id': conv_id}),
            {"message": "Should require payment again"},
            format='json',
        )
        self.assertEqual(blocked_again_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Coach can also manually toggle Free off before seeker uses it
        self.client.force_authenticate(user=self.coach_user)
        self.client.post(
            reverse('conversation-toggle-free', kwargs={'conversation_id': conv_id}),
            {"is_free": True},
            format='json',
        )
        off_res = self.client.post(
            reverse('conversation-toggle-free', kwargs={'conversation_id': conv_id}),
            {},
            format='json',
        )
        self.assertEqual(off_res.status_code, status.HTTP_200_OK)
        self.assertFalse(off_res.data['is_free_for_seeker'])
