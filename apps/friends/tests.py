from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from apps.friends.models import Friendship, Follow
import uuid

User = get_user_model()


class FriendsAPITest(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(
            email="user1@example.com",
            password="password123",
            username="user1"
        )
        self.user2 = User.objects.create_user(
            email="user2@example.com",
            password="password123",
            username="user2"
        )
        self.user3 = User.objects.create_user(
            email="user3@example.com",
            password="password123",
            username="user3"
        )
        self.friends_url = reverse('friends-list')
        self.suggestions_url = reverse('friend-suggestions')
        self.friend_request_url = reverse('friend-request')

    def test_list_friends(self):
        # Create an accepted friendship
        Friendship.objects.create(sender=self.user1, receiver=self.user2, status='ACCEPTED')
        self.client.force_authenticate(user=self.user1)
        response = self.client.get(self.friends_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['receiver'], self.user2.id)

    def test_create_friendship_request(self):
        self.client.force_authenticate(user=self.user1)
        # Create friendship request (sending user2 id as receiver)
        response = self.client.post(self.friends_url, {"receiver": self.user2.id})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['receiver'], self.user2.id)
        self.assertEqual(response.data['status'], 'PENDING')
        self.assertTrue(Friendship.objects.filter(sender=self.user1, receiver=self.user2, status='PENDING').exists())

    def test_friend_suggestions(self):
        # user3 should be suggested to user1 because they are not friends
        self.client.force_authenticate(user=self.user1)
        response = self.client.get(self.suggestions_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # suggestions should include user2 and user3 (excluding user1)
        # response should be paginated
        self.assertEqual(response.data['count'], 2)
        suggested_ids = [s['id'] for s in response.data['results']]
        self.assertIn(str(self.user2.id), suggested_ids)
        self.assertIn(str(self.user3.id), suggested_ids)

    def test_send_friend_request_success(self):
        self.client.force_authenticate(user=self.user1)
        response = self.client.post(self.friend_request_url, {"receiver_id": str(self.user2.id)})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['message'], "Friend request sent successfully.")
        self.assertTrue(Friendship.objects.filter(sender=self.user1, receiver=self.user2, status='PENDING').exists())
        self.assertTrue(Follow.objects.filter(follower=self.user1, following=self.user2).exists())

    def test_send_friend_request_removes_existing_request(self):
        self.client.force_authenticate(user=self.user1)
        # Initial request
        res1 = self.client.post(self.friend_request_url, {"receiver_id": str(self.user2.id)})
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Friendship.objects.filter(sender=self.user1, receiver=self.user2, status='PENDING').exists())
        self.assertTrue(Follow.objects.filter(follower=self.user1, following=self.user2).exists())

        # Second request to same user should remove the pending request
        res2 = self.client.post(self.friend_request_url, {"receiver_id": str(self.user2.id)})
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(res2.data['message'], "Friend request removed successfully.")
        self.assertFalse(Friendship.objects.filter(sender=self.user1, receiver=self.user2).exists())
        self.assertFalse(Follow.objects.filter(follower=self.user1, following=self.user2).exists())

        # Sending again creates a fresh request
        res3 = self.client.post(self.friend_request_url, {"receiver_id": str(self.user2.id)})
        self.assertEqual(res3.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res3.data['message'], "Friend request sent successfully.")
        self.assertTrue(Friendship.objects.filter(sender=self.user1, receiver=self.user2, status='PENDING').exists())

    def test_send_friend_request_removes_existing_reverse_request(self):
        # user2 sends request to user1
        self.client.force_authenticate(user=self.user2)
        res1 = self.client.post(self.friend_request_url, {"receiver_id": str(self.user1.id)})
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)

        # user1 sends request to user2 -> existing request is removed
        self.client.force_authenticate(user=self.user1)
        res2 = self.client.post(self.friend_request_url, {"receiver_id": str(self.user2.id)})
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(res2.data['message'], "Friend request removed successfully.")
        self.assertFalse(Friendship.objects.filter(sender=self.user2, receiver=self.user1).exists())
        self.assertFalse(Follow.objects.filter(follower=self.user2, following=self.user1).exists())

    def test_send_friend_request_to_self(self):
        self.client.force_authenticate(user=self.user1)
        response = self.client.post(self.friend_request_url, {"receiver_id": str(self.user1.id)})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['message'], "Cannot send a friend request to yourself.")

    def test_send_friend_request_when_already_friends(self):
        Friendship.objects.create(sender=self.user1, receiver=self.user2, status='ACCEPTED')
        self.client.force_authenticate(user=self.user1)
        response = self.client.post(self.friend_request_url, {"receiver_id": str(self.user2.id)})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['message'], "You are already friends.")

    def test_send_friend_request_missing_receiver_id(self):
        self.client.force_authenticate(user=self.user1)
        response = self.client.post(self.friend_request_url, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['error'], "Receiver ID is required.")


    def test_send_friend_request_nonexistent_user(self):
        self.client.force_authenticate(user=self.user1)
        non_existent_id = uuid.uuid4()
        response = self.client.post(self.friend_request_url, {"receiver_id": str(non_existent_id)})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['error'], "Receiver not found.")


class BlockIsolationAPITest(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            email="usera@example.com",
            password="password123",
            username="usera"
        )
        self.user_b = User.objects.create_user(
            email="userb@example.com",
            password="password123",
            username="userb"
        )
        self.block_url = reverse('block-user')
        self.unblock_url = reverse('unblock-user')
        self.blocked_list_url = reverse('blocked-users-list')

    def test_block_user_removes_follows_and_bidirectional_visibility(self):
        # 1. Establish mutual follow
        Follow.objects.create(follower=self.user_a, following=self.user_b)
        Follow.objects.create(follower=self.user_b, following=self.user_a)
        Friendship.objects.create(sender=self.user_a, receiver=self.user_b, status='ACCEPTED')

        # 2. User A blocks User B
        self.client.force_authenticate(user=self.user_a)
        resp = self.client.post(self.block_url, {"block_user_id": str(self.user_b.id)})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['message'], "User blocked successfully.")

        # 3. Follows in both directions must be completely deleted
        self.assertFalse(Follow.objects.filter(follower=self.user_a, following=self.user_b).exists())
        self.assertFalse(Follow.objects.filter(follower=self.user_b, following=self.user_a).exists())

        # 4. Blocker (User A) sees User B in their blocked list
        resp_a = self.client.get(self.blocked_list_url)
        self.assertEqual(resp_a.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_a.data['results']), 1)
        self.assertEqual(resp_a.data['results'][0]['id'], str(self.user_b.id))

        # 5. Blocked user (User B) sees empty list
        self.client.force_authenticate(user=self.user_b)
        resp_b = self.client.get(self.blocked_list_url)
        self.assertEqual(resp_b.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_b.data['results']), 0)

    def test_blocked_users_mutual_profile_invisibility(self):
        # User A blocks User B
        self.client.force_authenticate(user=self.user_a)
        self.client.post(self.block_url, {"block_user_id": str(self.user_b.id)})

        # User B viewing User A profile -> 404
        self.client.force_authenticate(user=self.user_b)
        profile_url_a = reverse('profile_detail', kwargs={'pk': self.user_a.id})
        res = self.client.get(profile_url_a)
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

        # User A viewing User B profile -> 404
        self.client.force_authenticate(user=self.user_a)
        profile_url_b = reverse('profile_detail', kwargs={'pk': self.user_b.id})
        res_b = self.client.get(profile_url_b)
        self.assertEqual(res_b.status_code, status.HTTP_404_NOT_FOUND)

    def test_blocked_users_cannot_send_friend_request(self):
        # User A blocks User B
        self.client.force_authenticate(user=self.user_a)
        self.client.post(self.block_url, {"block_user_id": str(self.user_b.id)})

        # User B cannot send request to User A
        self.client.force_authenticate(user=self.user_b)
        resp = self.client.post(reverse('friend-request'), {"receiver_id": str(self.user_a.id)})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # User A cannot send request to User B
        self.client.force_authenticate(user=self.user_a)
        resp = self.client.post(reverse('friend-request'), {"receiver_id": str(self.user_b.id)})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unblock_flow_only_blocker_can_unblock(self):
        # User A blocks User B
        self.client.force_authenticate(user=self.user_a)
        self.client.post(self.block_url, {"block_user_id": str(self.user_b.id)})

        # User B cannot unblock User A
        self.client.force_authenticate(user=self.user_b)
        resp = self.client.post(self.unblock_url, {"unblock_user_id": str(self.user_a.id)})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # User A can unblock User B
        self.client.force_authenticate(user=self.user_a)
        resp = self.client.post(self.unblock_url, {"unblock_user_id": str(self.user_b.id)})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['message'], "User unblocked successfully.")


