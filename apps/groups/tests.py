from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from apps.groups.models import (
    Group, GroupMembership, GroupPost, GroupReport, GroupInvite,
    MembershipRole, GroupJoinRequest, GroupJoinRequestStatus, PrivacyLevel
)

from apps.friends.models import Friendship
from apps.social.models import Post

User = get_user_model()


class GroupsAppAPITests(APITestCase):
    def setUp(self):
        # Create users
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="password123",
            username="owner"
        )
        self.member = User.objects.create_user(
            email="member@example.com",
            password="password123",
            username="member"
        )
        self.friend = User.objects.create_user(
            email="friend@example.com",
            password="password123",
            username="friend"
        )
        self.stranger = User.objects.create_user(
            email="stranger@example.com",
            password="password123",
            username="stranger"
        )

        # Set up friendship (owner & friend, member & friend)
        Friendship.objects.create(sender=self.owner, receiver=self.friend, status='ACCEPTED')
        Friendship.objects.create(sender=self.member, receiver=self.friend, status='ACCEPTED')

        # Create a group
        self.group = Group.objects.create(
            owner=self.owner,
            name="Test Group",
            description="Testing group features",
            privacy="PUBLIC",
            post_approval=False
        )
        # Owner membership
        GroupMembership.objects.create(group=self.group, user=self.owner, role=MembershipRole.OWNER)

        # Add member to group
        self.membership = GroupMembership.objects.create(group=self.group, user=self.member, role=MembershipRole.MEMBER)

    # --- GROUP POSTS TESTS ---

    def test_create_group_post(self):
        self.client.force_authenticate(user=self.member)
        url = reverse('group-post-list-create', kwargs={'group_id': self.group.id})
        data = {
            "caption": "Hello this is a group post!",
            "is_anonymous": False
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['caption'], "Hello this is a group post!")
        self.assertEqual(response.data['user']['email'], self.member.email)
        self.assertFalse(response.data['is_anonymous'])
        self.assertTrue(response.data['is_approved'])  # because group.post_approval is False
        self.assertTrue(response.data['is_owner'])

    def test_create_anonymous_group_post(self):
        self.client.force_authenticate(user=self.member)
        url = reverse('group-post-list-create', kwargs={'group_id': self.group.id})
        data = {
            "caption": "Secret post!",
            "is_anonymous": True
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['caption'], "Secret post!")
        self.assertIsNone(response.data['user'])  # should be masked in response
        self.assertTrue(response.data['is_anonymous'])
        self.assertTrue(response.data['is_owner'])

        # Verify it is stored in database with the actual user
        group_post = GroupPost.objects.get(id=response.data['id'])
        self.assertEqual(group_post.post.user, self.member)

    def test_group_post_is_owner_flag(self):
        # Create an anonymous post by member
        anon_post = GroupPost.objects.create(
            group=self.group,
            post=Post.objects.create(user=self.member, caption="Anonymous post"),
            is_approved=True,
            is_anonymous=True
        )
        # Create a regular post by owner
        owner_post = GroupPost.objects.create(
            group=self.group,
            post=Post.objects.create(user=self.owner, caption="Owner post"),
            is_approved=True,
            is_anonymous=False
        )

        # Authenticate as member
        self.client.force_authenticate(user=self.member)
        list_url = reverse('group-post-list-create', kwargs={'group_id': self.group.id})
        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = {p['id']: p for p in response.data['results']}

        # Member should see is_owner=True for anon_post, is_owner=False for owner_post
        self.assertTrue(results[str(anon_post.id)]['is_owner'])
        self.assertIsNone(results[str(anon_post.id)]['user'])
        self.assertFalse(results[str(owner_post.id)]['is_owner'])

        # Detail view as member
        detail_anon = self.client.get(reverse('group-post-retrieve-update-destroy', kwargs={'pk': anon_post.id}))
        self.assertEqual(detail_anon.status_code, status.HTTP_200_OK)
        self.assertTrue(detail_anon.data['is_owner'])
        self.assertIsNone(detail_anon.data['user'])

        detail_owner = self.client.get(reverse('group-post-retrieve-update-destroy', kwargs={'pk': owner_post.id}))
        self.assertEqual(detail_owner.status_code, status.HTTP_200_OK)
        self.assertFalse(detail_owner.data['is_owner'])

        # Authenticate as owner
        self.client.force_authenticate(user=self.owner)
        response_owner = self.client.get(list_url)
        results_owner = {p['id']: p for p in response_owner.data['results']}
        self.assertFalse(results_owner[str(anon_post.id)]['is_owner'])
        self.assertTrue(results_owner[str(owner_post.id)]['is_owner'])

    def test_create_group_post_requires_membership(self):
        self.client.force_authenticate(user=self.stranger)
        url = reverse('group-post-list-create', kwargs={'group_id': self.group.id})
        data = {"caption": "I am not a member!"}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_update_group_post(self):
        self.client.force_authenticate(user=self.member)
        # Create a post first
        group_post = GroupPost.objects.create(
            group=self.group,
            post=Post.objects.create(user=self.member, caption="Initial caption"),
            is_approved=True
        )
        url = reverse('group-post-retrieve-update-destroy', kwargs={'pk': group_post.id})
        data = {"caption": "Updated caption!"}
        response = self.client.patch(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['caption'], "Updated caption!")

    def test_delete_group_post(self):
        self.client.force_authenticate(user=self.member)
        group_post = GroupPost.objects.create(
            group=self.group,
            post=Post.objects.create(user=self.member, caption="To be deleted"),
            is_approved=True
        )
        url = reverse('group-post-retrieve-update-destroy', kwargs={'pk': group_post.id})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(GroupPost.objects.filter(id=group_post.id).exists())

    # --- USER REPORTS TESTS ---

    def test_report_user_in_group(self):
        self.client.force_authenticate(user=self.member)
        url = reverse('group-report-list-create', kwargs={'group_id': self.group.id})
        data = {
            "reported_user": self.owner.id,
            "reason": "Harassment",
            "details": "Sent inappropriate messages in group chat."
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['reason'], "Harassment")
        self.assertEqual(response.data['status'], "PENDING")

    def test_admin_list_reports(self):
        # Create a report
        GroupReport.objects.create(
            reporter=self.member,
            group=self.group,
            reported_user=self.owner,
            reason="Harassment"
        )
        # Authenticate as non-admin
        self.client.force_authenticate(user=self.member)
        url = reverse('group-report-list-create', kwargs={'group_id': self.group.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Authenticate as group owner (admin)
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['reason'], "Harassment")

    def test_resolve_report(self):
        report = GroupReport.objects.create(
            reporter=self.member,
            group=self.group,
            reported_user=self.owner,
            reason="Harassment"
        )
        url = reverse('group-report-resolve', kwargs={'pk': report.id})
        data = {"resolution_message": "Warning issued to owner."}

        # Resolve as non-admin
        self.client.force_authenticate(user=self.member)
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Resolve as owner (admin)
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "RESOLVED")
        self.assertEqual(response.data['resolution_message'], "Warning issued to owner.")
        self.assertIsNotNone(response.data['resolved_at'])

    # --- INVITATIONS AND SUGGESTIONS TESTS ---

    def test_friends_to_invite_list(self):
        self.client.force_authenticate(user=self.owner)
        url = reverse('group-friends-to-invite', kwargs={'group_id': self.group.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # self.friend is a friend of owner and not in the group.
        # self.member is also a friend (not explicitly, owner only friended self.friend)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(self.friend.id))

    def test_invite_friend_to_group(self):
        self.client.force_authenticate(user=self.owner)
        url = reverse('group-invite-friend', kwargs={'group_id': self.group.id})
        data = {"user_id": self.friend.id}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['receiver']['id'], str(self.friend.id))
        self.assertEqual(response.data['status'], "PENDING")

    def test_accept_invitation(self):
        invite = GroupInvite.objects.create(
            group=self.group,
            sender=self.owner,
            receiver=self.friend,
            status='PENDING'
        )
        url = reverse('group-invite-accept', kwargs={'pk': invite.id})

        # Try accepting with wrong user
        self.client.force_authenticate(user=self.member)
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Accept with correct user
        self.client.force_authenticate(user=self.friend)
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "ACCEPTED")

        # Verify friend is now a member of the group
        self.assertTrue(GroupMembership.objects.filter(group=self.group, user=self.friend).exists())

    def test_decline_invitation(self):
        invite = GroupInvite.objects.create(
            group=self.group,
            sender=self.owner,
            receiver=self.friend,
            status='PENDING'
        )
        url = reverse('group-invite-decline', kwargs={'pk': invite.id})

        self.client.force_authenticate(user=self.friend)
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], "DECLINED")
        self.assertFalse(GroupMembership.objects.filter(group=self.group, user=self.friend).exists())


class AnonymousIdentityAPITests(APITestCase):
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
        self.non_member = User.objects.create_user(
            email="nonmember@example.com",
            password="password123",
            username="nonmember"
        )

        # Create two groups
        self.group_a = Group.objects.create(
            name="Group Alpha",
            owner=self.user1,
            privacy="PUBLIC",
            post_approval=False
        )
        GroupMembership.objects.create(group=self.group_a, user=self.user1, role=MembershipRole.OWNER)
        GroupMembership.objects.create(group=self.group_a, user=self.user2, role=MembershipRole.MEMBER)

        self.group_b = Group.objects.create(
            name="Group Beta",
            owner=self.user1,
            privacy="PUBLIC",
            post_approval=False
        )
        GroupMembership.objects.create(group=self.group_b, user=self.user1, role=MembershipRole.OWNER)

    def test_anonymous_post_creation_returns_author_and_masks_user(self):
        self.client.force_authenticate(user=self.user1)
        url = reverse('group-post-list-create', kwargs={'group_id': self.group_a.id})
        response = self.client.post(url, {"caption": "Anon post in Alpha", "is_anonymous": True})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['is_anonymous'])
        self.assertIsNone(response.data['user'])
        self.assertIn('author', response.data)
        self.assertTrue(response.data['author']['is_anonymous'])
        self.assertTrue(response.data['author']['display_name'].startswith("Anonymous participant "))

        # Verify DB association
        group_post = GroupPost.objects.get(id=response.data['id'])
        self.assertEqual(group_post.post.user, self.user1)

    def test_anonymous_post_and_comment_by_same_user_share_participant_number(self):
        self.client.force_authenticate(user=self.user1)
        # Create anonymous post
        post_url = reverse('group-post-list-create', kwargs={'group_id': self.group_a.id})
        post_resp = self.client.post(post_url, {"caption": "My anon post", "is_anonymous": True})
        post_author_name = post_resp.data['author']['display_name']
        group_post_id = post_resp.data['id']

        # Create anonymous comment on that post
        comment_url = reverse('post-comment', kwargs={'pk': group_post_id})
        comment_resp = self.client.post(comment_url, {"content": "My anon comment", "is_anonymous": True})
        self.assertEqual(comment_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(comment_resp.data['is_anonymous'])
        self.assertIsNone(comment_resp.data['user'])
        self.assertEqual(comment_resp.data['author']['display_name'], post_author_name)

    def test_ordinary_post_and_comment_creation_remain_unchanged(self):
        self.client.force_authenticate(user=self.user1)
        post_url = reverse('group-post-list-create', kwargs={'group_id': self.group_a.id})
        post_resp = self.client.post(post_url, {"caption": "Ordinary post", "is_anonymous": False})
        self.assertEqual(post_resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(post_resp.data['is_anonymous'])
        self.assertIsNotNone(post_resp.data['user'])
        self.assertEqual(post_resp.data['user']['email'], self.user1.email)
        self.assertFalse(post_resp.data['author']['is_anonymous'])

        comment_url = reverse('post-comment', kwargs={'pk': post_resp.data['id']})
        comment_resp = self.client.post(comment_url, {"content": "Ordinary comment", "is_anonymous": False})
        self.assertEqual(comment_resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(comment_resp.data['is_anonymous'])
        self.assertIsNotNone(comment_resp.data['user'])
        self.assertEqual(comment_resp.data['user']['email'], self.user1.email)
        self.assertFalse(comment_resp.data['author']['is_anonymous'])

    def test_multiple_comments_and_replies_reuse_number(self):
        self.client.force_authenticate(user=self.user1)
        post_url = reverse('group-post-list-create', kwargs={'group_id': self.group_a.id})
        post_resp = self.client.post(post_url, {"caption": "Post 1", "is_anonymous": True})
        expected_author = post_resp.data['author']['display_name']

        comment_url = reverse('post-comment', kwargs={'pk': post_resp.data['id']})
        c1 = self.client.post(comment_url, {"content": "Comment 1", "is_anonymous": True})
        self.assertEqual(c1.data['author']['display_name'], expected_author)

        c2 = self.client.post(comment_url, {"content": "Comment 2", "is_anonymous": True})
        self.assertEqual(c2.data['author']['display_name'], expected_author)

        reply_url = reverse('comment-reply', kwargs={'pk': c1.data['id']})
        reply = self.client.post(reply_url, {"content": "Reply 1", "is_anonymous": True})
        self.assertEqual(reply.data['author']['display_name'], expected_author)

    def test_different_users_receive_different_numbers_in_same_group(self):
        self.client.force_authenticate(user=self.user1)
        post_url = reverse('group-post-list-create', kwargs={'group_id': self.group_a.id})
        post_resp = self.client.post(post_url, {"caption": "Post by user1", "is_anonymous": True})
        user1_name = post_resp.data['author']['display_name']

        self.client.force_authenticate(user=self.user2)
        comment_url = reverse('post-comment', kwargs={'pk': post_resp.data['id']})
        comment_resp = self.client.post(comment_url, {"content": "Comment by user2", "is_anonymous": True})
        user2_name = comment_resp.data['author']['display_name']

        self.assertNotEqual(user1_name, user2_name)

    def test_same_user_receives_different_number_in_another_group(self):
        self.client.force_authenticate(user=self.user1)
        post_a_url = reverse('group-post-list-create', kwargs={'group_id': self.group_a.id})
        resp_a = self.client.post(post_a_url, {"caption": "Post in Group A", "is_anonymous": True})
        name_a = resp_a.data['author']['display_name']

        post_b_url = reverse('group-post-list-create', kwargs={'group_id': self.group_b.id})
        resp_b = self.client.post(post_b_url, {"caption": "Post in Group B", "is_anonymous": True})
        name_b = resp_b.data['author']['display_name']

        self.assertNotEqual(name_a, name_b)

    def test_repeated_requests_do_not_create_duplicate_identities(self):
        from apps.groups.models import AnonymousIdentity
        from apps.groups.services.anonymous import get_or_create_anonymous_identity

        ident1 = get_or_create_anonymous_identity(self.user1, self.group_a)
        ident2 = get_or_create_anonymous_identity(self.user1, self.group_a)
        self.assertEqual(ident1.id, ident2.id)
        self.assertEqual(ident1.public_number, ident2.public_number)
        self.assertEqual(
            AnonymousIdentity.objects.filter(group=self.group_a, user=self.user1).count(),
            1
        )

    def test_anonymous_api_responses_do_not_expose_real_user_information(self):
        self.client.force_authenticate(user=self.user1)
        post_url = reverse('group-post-list-create', kwargs={'group_id': self.group_a.id})
        post_resp = self.client.post(post_url, {"caption": "Privacy check", "is_anonymous": True})
        self.assertIsNone(post_resp.data['user'])
        self.assertNotIn(self.user1.email, str(post_resp.data))
        self.assertNotIn(str(self.user1.id), str(post_resp.data))

        # Check in comment list
        comment_url = reverse('post-comment', kwargs={'pk': post_resp.data['id']})
        self.client.post(comment_url, {"content": "Private comment", "is_anonymous": True})
        list_resp = self.client.get(comment_url)
        comment_data = list_resp.data['results'][0]
        self.assertIsNone(comment_data['user'])
        self.assertNotIn(self.user1.email, str(comment_data))
        self.assertNotIn(str(self.user1.id), str(comment_data))

    def test_anonymous_comment_requires_group_membership(self):
        # Create group post
        self.client.force_authenticate(user=self.user1)
        post_url = reverse('group-post-list-create', kwargs={'group_id': self.group_a.id})
        post_resp = self.client.post(post_url, {"caption": "Alpha post", "is_anonymous": True})

        # Non-member attempts anonymous comment
        self.client.force_authenticate(user=self.non_member)
        comment_url = reverse('post-comment', kwargs={'pk': post_resp.data['id']})
        resp = self.client.post(comment_url, {"content": "Intruder comment", "is_anonymous": True})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_comment_on_non_group_post_fails(self):
        # Create normal social post (no group)
        normal_post = Post.objects.create(user=self.user1, caption="Normal social post")
        self.client.force_authenticate(user=self.user1)
        comment_url = reverse('post-comment', kwargs={'pk': normal_post.id})
        resp = self.client.post(comment_url, {"content": "Cannot be anon", "is_anonymous": True})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('is_anonymous', resp.data)

    def test_legacy_anonymous_records_handled_safely(self):
        # Legacy post without user
        post = Post.objects.create(user=None, caption="Legacy anonymous post")
        gp = GroupPost.objects.create(group=self.group_a, post=post, is_anonymous=True, is_approved=True)

        self.client.force_authenticate(user=self.user1)
        detail_url = reverse('group-post-retrieve-update-destroy', kwargs={'pk': gp.id})
        resp = self.client.get(detail_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsNone(resp.data['user'])
        self.assertTrue(resp.data['is_anonymous'])
        self.assertEqual(resp.data['author']['display_name'], "Anonymous participant")

        # Legacy comment without user
        from apps.social.models import Comment
        comment = Comment.objects.create(post=post, user=None, content="Legacy comment", is_anonymous=True)
        comment_url = reverse('post-comment', kwargs={'pk': post.id})
        list_resp = self.client.get(comment_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['results'][0]['author']['display_name'], "Anonymous participant")


from rest_framework.test import APITransactionTestCase


class AnonymousIdentityConcurrencyTests(APITransactionTestCase):
    def test_concurrent_identity_creation_does_not_produce_duplicates(self):
        from concurrent.futures import ThreadPoolExecutor
        from apps.groups.models import AnonymousIdentity, Group, GroupMembership, MembershipRole
        from apps.groups.services.anonymous import get_or_create_anonymous_identity
        from django.db import connection

        user = User.objects.create_user(
            email="concurrent@example.com",
            password="password123",
            username="concurrent"
        )
        group = Group.objects.create(name="Concurrent Group", owner=user)
        GroupMembership.objects.create(group=group, user=user, role=MembershipRole.OWNER)

        def create_for_user(u):
            connection.close()
            return get_or_create_anonymous_identity(u, group)

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(create_for_user, [user] * 4))

        public_numbers = {r.public_number for r in results}
        self.assertEqual(len(public_numbers), 1)
        self.assertEqual(
            AnonymousIdentity.objects.filter(group=group, user=user).count(),
            1
        )


class GroupAdminAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="group_owner@example.com",
            password="password123",
            username="group_owner"
        )
        self.member1 = User.objects.create_user(
            email="member1@example.com",
            password="password123",
            username="member1"
        )
        self.member2 = User.objects.create_user(
            email="member2@example.com",
            password="password123",
            username="member2"
        )
        self.non_member = User.objects.create_user(
            email="non_member@example.com",
            password="password123",
            username="non_member"
        )

        self.group = Group.objects.create(name="Admin Test Group", owner=self.owner)
        GroupMembership.objects.create(group=self.group, user=self.owner, role=MembershipRole.OWNER)
        self.membership1 = GroupMembership.objects.create(group=self.group, user=self.member1, role=MembershipRole.MEMBER)
        self.membership2 = GroupMembership.objects.create(group=self.group, user=self.member2, role=MembershipRole.MEMBER)

    def test_owner_can_add_admin_via_body(self):
        self.client.force_authenticate(user=self.owner)
        url = reverse('group-admin-list-create', kwargs={'group_id': self.group.id})
        response = self.client.post(url, {'user_id': str(self.member1.id)})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['role'], MembershipRole.ADMIN)

        self.membership1.refresh_from_db()
        self.assertEqual(self.membership1.role, MembershipRole.ADMIN)

        from apps.main.models import Notification
        notif = Notification.objects.filter(user=self.member1, type='GROUP_ADMIN_PROMOTED').first()
        self.assertIsNotNone(notif)
        self.assertIn("made an admin", notif.body)

    def test_owner_can_add_admin_via_url_param(self):
        self.client.force_authenticate(user=self.owner)
        url = reverse('group-admin-detail', kwargs={'group_id': self.group.id, 'user_id': self.member2.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['role'], MembershipRole.ADMIN)

        self.membership2.refresh_from_db()
        self.assertEqual(self.membership2.role, MembershipRole.ADMIN)

    def test_owner_can_remove_admin(self):
        self.client.force_authenticate(user=self.owner)
        self.membership1.role = MembershipRole.ADMIN
        self.membership1.save()

        url = reverse('group-admin-detail', kwargs={'group_id': self.group.id, 'user_id': self.member1.id})
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['membership']['role'], MembershipRole.MEMBER)

        self.membership1.refresh_from_db()
        self.assertEqual(self.membership1.role, MembershipRole.MEMBER)

        from apps.main.models import Notification
        notif = Notification.objects.filter(user=self.member1, type='GROUP_ADMIN_REMOVED').first()
        self.assertIsNotNone(notif)

    def test_non_owner_cannot_add_or_remove_admin(self):
        self.membership1.role = MembershipRole.ADMIN
        self.membership1.save()
        self.client.force_authenticate(user=self.member1)

        url = reverse('group-admin-list-create', kwargs={'group_id': self.group.id})
        response = self.client.post(url, {'user_id': str(self.member2.id)})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        url_remove = reverse('group-admin-detail', kwargs={'group_id': self.group.id, 'user_id': self.member1.id})
        response_remove = self.client.delete(url_remove)
        self.assertEqual(response_remove.status_code, status.HTTP_403_FORBIDDEN)

    def test_cannot_make_non_member_an_admin(self):
        self.client.force_authenticate(user=self.owner)
        url = reverse('group-admin-list-create', kwargs={'group_id': self.group.id})
        response = self.client.post(url, {'user_id': str(self.non_member.id)})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("User must be a member", response.data['detail'])

    def test_cannot_remove_non_admin(self):
        self.client.force_authenticate(user=self.owner)
        url = reverse('group-admin-detail', kwargs={'group_id': self.group.id, 'user_id': self.member2.id})
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("User is not an admin", response.data['detail'])

    def test_list_group_admins(self):
        self.membership1.role = MembershipRole.ADMIN
        self.membership1.save()

        self.client.force_authenticate(user=self.member2)
        url = reverse('group-admin-list-create', kwargs={'group_id': self.group.id})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        admin_user_ids = [item['user']['id'] for item in response.data]
        self.assertIn(str(self.owner.id), admin_user_ids)
        self.assertIn(str(self.member1.id), admin_user_ids)
        self.assertNotIn(str(self.member2.id), admin_user_ids)


class GroupJoinRequestAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_join@example.com",
            password="password123",
            username="owner_join"
        )
        self.admin = User.objects.create_user(
            email="admin_join@example.com",
            password="password123",
            username="admin_join"
        )
        self.applicant = User.objects.create_user(
            email="applicant@example.com",
            password="password123",
            username="applicant"
        )
        self.stranger = User.objects.create_user(
            email="stranger_join@example.com",
            password="password123",
            username="stranger_join"
        )

        # Public group
        self.public_group = Group.objects.create(
            name="Public Group",
            owner=self.owner,
            privacy=PrivacyLevel.PUBLIC
        )
        GroupMembership.objects.create(group=self.public_group, user=self.owner, role=MembershipRole.OWNER)

        # Private group
        self.private_group = Group.objects.create(
            name="Private Group",
            owner=self.owner,
            privacy=PrivacyLevel.PRIVATE
        )
        GroupMembership.objects.create(group=self.private_group, user=self.owner, role=MembershipRole.OWNER)
        GroupMembership.objects.create(group=self.private_group, user=self.admin, role=MembershipRole.ADMIN)

        # Secret group
        self.secret_group = Group.objects.create(
            name="Secret Group",
            owner=self.owner,
            privacy=PrivacyLevel.SECRET
        )
        GroupMembership.objects.create(group=self.secret_group, user=self.owner, role=MembershipRole.OWNER)

    def test_public_group_direct_join(self):
        self.client.force_authenticate(user=self.applicant)
        url = reverse('group-join', kwargs={'pk': self.public_group.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['role'], MembershipRole.MEMBER)
        self.assertTrue(
            GroupMembership.objects.filter(group=self.public_group, user=self.applicant).exists()
        )
        self.public_group.refresh_from_db()
        self.assertEqual(self.public_group.member_count, 2)

    def test_private_group_join_creates_pending_request_and_notifies_admins(self):
        self.client.force_authenticate(user=self.applicant)
        url = reverse('group-join', kwargs={'pk': self.private_group.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'PENDING')
        self.assertIn("join_request", response.data)
        self.assertEqual(response.data['join_request']['status'], GroupJoinRequestStatus.PENDING)

        # Verify not yet a member
        self.assertFalse(
            GroupMembership.objects.filter(group=self.private_group, user=self.applicant).exists()
        )

        # Verify DB join request
        join_req = GroupJoinRequest.objects.filter(group=self.private_group, user=self.applicant).first()
        self.assertIsNotNone(join_req)
        self.assertEqual(join_req.status, GroupJoinRequestStatus.PENDING)

        # Verify notifications sent to owner and admin
        from apps.main.models import Notification
        notif_owner = Notification.objects.filter(user=self.owner, type='GROUP_JOIN_REQUESTED').first()
        notif_admin = Notification.objects.filter(user=self.admin, type='GROUP_JOIN_REQUESTED').first()
        self.assertIsNotNone(notif_owner)
        self.assertIsNotNone(notif_admin)
        self.assertIn("requested to join 'Private Group'", notif_owner.body)

    def test_duplicate_pending_join_request_fails(self):
        GroupJoinRequest.objects.create(
            group=self.private_group,
            user=self.applicant,
            status=GroupJoinRequestStatus.PENDING
        )
        self.client.force_authenticate(user=self.applicant)
        url = reverse('group-join', kwargs={'pk': self.private_group.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already pending", response.data['detail'])

    def test_secret_group_join_denied(self):
        self.client.force_authenticate(user=self.applicant)
        url = reverse('group-join', kwargs={'pk': self.secret_group.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Secret groups can only be joined via direct invitation", response.data['detail'])

    def test_existing_member_cannot_join_again(self):
        self.client.force_authenticate(user=self.owner)
        url = reverse('group-join', kwargs={'pk': self.public_group.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already a member", response.data['detail'])

    def test_admin_and_owner_can_list_join_requests(self):
        req = GroupJoinRequest.objects.create(
            group=self.private_group,
            user=self.applicant,
            status=GroupJoinRequestStatus.PENDING
        )

        url = reverse('group-join-request-list', kwargs={'group_id': self.private_group.id})

        # Owner lists
        self.client.force_authenticate(user=self.owner)
        resp_owner = self.client.get(url)
        self.assertEqual(resp_owner.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_owner.data['count'], 1)
        self.assertEqual(resp_owner.data['results'][0]['id'], str(req.id))

        # Admin lists
        self.client.force_authenticate(user=self.admin)
        resp_admin = self.client.get(url)
        self.assertEqual(resp_admin.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_admin.data['count'], 1)

        # Stranger cannot list
        self.client.force_authenticate(user=self.stranger)
        resp_stranger = self.client.get(url)
        self.assertEqual(resp_stranger.status_code, status.HTTP_403_FORBIDDEN)

    def test_accept_join_request_by_admin(self):
        req = GroupJoinRequest.objects.create(
            group=self.private_group,
            user=self.applicant,
            status=GroupJoinRequestStatus.PENDING
        )
        url = reverse('group-join-request-accept', kwargs={'group_id': self.private_group.id, 'pk': req.id})

        self.client.force_authenticate(user=self.admin)
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], GroupJoinRequestStatus.ACCEPTED)

        # Verify DB status
        req.refresh_from_db()
        self.assertEqual(req.status, GroupJoinRequestStatus.ACCEPTED)
        self.assertEqual(req.responded_by, self.admin)
        self.assertIsNotNone(req.responded_at)

        # Verify membership created
        membership = GroupMembership.objects.filter(group=self.private_group, user=self.applicant).first()
        self.assertIsNotNone(membership)
        self.assertEqual(membership.role, MembershipRole.MEMBER)

        # Verify notification sent to applicant
        from apps.main.models import Notification
        notif = Notification.objects.filter(user=self.applicant, type='GROUP_JOIN_ACCEPTED').first()
        self.assertIsNotNone(notif)
        self.assertIn("has been accepted", notif.body)

    def test_decline_join_request_by_owner(self):
        req = GroupJoinRequest.objects.create(
            group=self.private_group,
            user=self.applicant,
            status=GroupJoinRequestStatus.PENDING
        )
        url = reverse('group-join-request-decline', kwargs={'group_id': self.private_group.id, 'pk': req.id})

        self.client.force_authenticate(user=self.owner)
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], GroupJoinRequestStatus.DECLINED)

        # Verify DB status
        req.refresh_from_db()
        self.assertEqual(req.status, GroupJoinRequestStatus.DECLINED)
        self.assertEqual(req.responded_by, self.owner)
        self.assertIsNotNone(req.responded_at)

        # Verify NO membership created
        self.assertFalse(
            GroupMembership.objects.filter(group=self.private_group, user=self.applicant).exists()
        )

        # Verify notification sent to applicant
        from apps.main.models import Notification
        notif = Notification.objects.filter(user=self.applicant, type='GROUP_JOIN_DECLINED').first()
        self.assertIsNotNone(notif)
        self.assertIn("has been declined", notif.body)

    def test_cannot_accept_already_handled_request(self):
        req = GroupJoinRequest.objects.create(
            group=self.private_group,
            user=self.applicant,
            status=GroupJoinRequestStatus.DECLINED
        )
        url = reverse('group-join-request-accept', kwargs={'group_id': self.private_group.id, 'pk': req.id})

        self.client.force_authenticate(user=self.admin)
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Only pending join requests", response.data['detail'])

    def test_declined_user_can_request_to_join_again(self):
        GroupJoinRequest.objects.create(
            group=self.private_group,
            user=self.applicant,
            status=GroupJoinRequestStatus.DECLINED
        )
        self.client.force_authenticate(user=self.applicant)
        url = reverse('group-join', kwargs={'pk': self.private_group.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'PENDING')
        self.assertEqual(
            GroupJoinRequest.objects.filter(group=self.private_group, user=self.applicant, status=GroupJoinRequestStatus.PENDING).count(),
            1
        )

    def test_private_group_members_list_access_and_privacy_toggle(self):
        members_url = reverse('group-members-list', kwargs={'pk': self.private_group.id})

        # Non-member cannot list private group members
        self.client.force_authenticate(user=self.stranger)
        resp_stranger = self.client.get(members_url)
        self.assertEqual(resp_stranger.status_code, status.HTTP_403_FORBIDDEN)

        # Approved member/admin CAN list private group members
        self.client.force_authenticate(user=self.admin)
        resp_admin = self.client.get(members_url)
        self.assertEqual(resp_admin.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_admin.data['count'], 2)

        # Owner switches privacy to lowercase "public" -> normalized to PUBLIC
        detail_url = reverse('group-retrieve-update-destroy', kwargs={'pk': self.private_group.id})
        self.client.force_authenticate(user=self.owner)
        patch_resp = self.client.patch(detail_url, {'privacy': 'public'}, format='json')
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data['privacy'], PrivacyLevel.PUBLIC)
        self.assertTrue(patch_resp.data['is_admin'])
        self.assertTrue(patch_resp.data['is_member'])

        # Now any authenticated user can view members
        self.client.force_authenticate(user=self.stranger)
        resp_public = self.client.get(members_url)
        self.assertEqual(resp_public.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_public.data['count'], 2)

    def test_group_reports_clear_after_resolve_and_post_deletion(self):
        # Create two pending reports (one linked to a post)
        post = Post.objects.create(user=self.applicant, caption="Reported group post")
        GroupPost.objects.create(group=self.private_group, post=post, is_approved=True)
        GroupMembership.objects.create(group=self.private_group, user=self.applicant, role=MembershipRole.MEMBER)

        report_user = GroupReport.objects.create(
            reporter=self.applicant,
            group=self.private_group,
            reported_user=self.admin,
            reason="Spam"
        )
        report_post = GroupReport.objects.create(
            reporter=self.admin,
            group=self.private_group,
            reported_user=self.applicant,
            post=post,
            reason="Abusive post"
        )

        reports_url = reverse('group-report-list-create', kwargs={'group_id': self.private_group.id})
        self.client.force_authenticate(user=self.owner)

        # Default list shows both pending reports
        list_resp = self.client.get(reports_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 2)

        # Resolve report_user without requiring a custom message -> cleared from default list
        resolve_url = reverse('group-report-resolve', kwargs={'pk': report_user.id})
        res_resp = self.client.post(resolve_url, {}, format='json')
        self.assertEqual(res_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(res_resp.data['status'], 'RESOLVED')

        after_resolve_list = self.client.get(reports_url)
        self.assertEqual(after_resolve_list.data['count'], 1)
        self.assertEqual(after_resolve_list.data['results'][0]['id'], str(report_post.id))

        # Status=RESOLVED and ALL filters still work
        self.assertEqual(self.client.get(f"{reports_url}?status=RESOLVED").data['count'], 1)
        self.assertEqual(self.client.get(f"{reports_url}?status=ALL").data['count'], 2)

        # Group admin deletes the reported post via /api/v1/social/posts/<id>/ -> allowed & auto-resolves report_post
        self.client.force_authenticate(user=self.admin)
        social_post_url = reverse('post-detail', kwargs={'pk': post.id})
        detail_resp = self.client.get(social_post_url)
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(detail_resp.data['is_group_admin'])
        self.assertTrue(detail_resp.data['can_delete'])

        del_resp = self.client.delete(social_post_url)
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Post.objects.filter(id=post.id).exists())

        report_post.refresh_from_db()
        self.assertEqual(report_post.status, 'RESOLVED')
        self.assertEqual(self.client.get(reports_url).data['count'], 0)

    def test_group_owner_and_admin_remove_member(self):
        extra_member = User.objects.create_user(
            email="harasser@example.com",
            password="password123",
            username="harasser",
        )
        GroupMembership.objects.create(
            group=self.private_group,
            user=extra_member,
            role=MembershipRole.MEMBER,
        )
        GroupMembership.objects.create(
            group=self.private_group,
            user=self.applicant,
            role=MembershipRole.MEMBER,
        )
        self.private_group.member_count = 4
        self.private_group.save(update_fields=['member_count'])

        # Regular member cannot remove anyone
        self.client.force_authenticate(user=self.applicant)
        remove_url = reverse(
            'group-member-remove',
            kwargs={'group_id': self.private_group.id, 'user_id': extra_member.id},
        )
        self.assertEqual(
            self.client.post(remove_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Admin cannot remove group owner or another admin (owner)
        self.client.force_authenticate(user=self.admin)
        remove_owner_url = reverse(
            'group-member-remove',
            kwargs={'group_id': self.private_group.id, 'user_id': self.owner.id},
        )
        self.assertEqual(
            self.client.post(remove_owner_url).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Admin CAN remove a regular member
        resp_admin = self.client.post(remove_url)
        self.assertEqual(resp_admin.status_code, status.HTTP_200_OK)
        self.assertFalse(
            GroupMembership.objects.filter(
                group=self.private_group,
                user=extra_member,
            ).exists()
        )
        self.private_group.refresh_from_db()
        self.assertEqual(self.private_group.member_count, 3)

        # Owner can also remove an admin via DELETE
        remove_admin_url = reverse(
            'group-member-remove',
            kwargs={'group_id': self.private_group.id, 'user_id': self.admin.id},
        )
        self.client.force_authenticate(user=self.owner)
        resp_owner = self.client.delete(remove_admin_url)
        self.assertEqual(resp_owner.status_code, status.HTTP_200_OK)
        self.assertFalse(
            GroupMembership.objects.filter(
                group=self.private_group,
                user=self.admin,
            ).exists()
        )
        self.private_group.refresh_from_db()
        self.assertEqual(self.private_group.member_count, 2)




