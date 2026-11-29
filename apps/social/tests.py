from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from datetime import timedelta
from apps.accounts.models import User
from apps.social.models import Story, Post, Comment
from apps.friends.models import Friendship
import uuid

class StoriesAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="user@example.com",
            password="password123",
            username="user"
        )
        self.client.force_authenticate(user=self.user)
        self.stories_url = reverse('story-list-create')

    def test_create_and_list_story(self):
        # Create a valid image file
        image_file = SimpleUploadedFile("test_story.png", b"file_content", content_type="image/png")
        
        response = self.client.post(self.stories_url, {
            "media": image_file,
            "media_type": "image/png"
        }, format='multipart')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['media_type'], "image/png")
        self.assertIsNotNone(response.data['expires_at'])
        
        # Test listing stories
        response = self.client.get(self.stories_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['media_type'], "image/png")

    def test_create_story_invalid_file_type(self):
        # Create an invalid file type (e.g. text/pdf)
        invalid_file = SimpleUploadedFile("test_story.txt", b"file_content", content_type="text/plain")
        
        response = self.client.post(self.stories_url, {
            "media": invalid_file,
            "media_type": "text/plain"
        }, format='multipart')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("media", response.data)
        self.assertEqual(response.data["media"][0], "File type not supported.")

    def test_retrieve_and_destroy_story(self):
        image_file = SimpleUploadedFile("test_story.png", b"file_content", content_type="image/png")
        story = Story.objects.create(
            user=self.user,
            media=image_file,
            media_type="image/png",
            expires_at="2026-08-04T12:00:00Z"
        )
        
        detail_url = reverse('story-detail', kwargs={'pk': story.id})
        
        # Retrieve story
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(story.id))
        
        # Delete story
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Story.objects.filter(id=story.id).exists())


class FriendStoriesAPITest(APITestCase):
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
        self.user_c = User.objects.create_user(
            email="userc@example.com",
            password="password123",
            username="userc"
        )
        # User A and User B are friends
        Friendship.objects.create(
            sender=self.user_a,
            receiver=self.user_b,
            status=Friendship.FriendshipStatus.ACCEPTED
        )
        self.client.force_authenticate(user=self.user_a)
        self.friend_stories_url = reverse('story-friends-list')

    def test_list_friend_stories_success(self):
        image_file_b = SimpleUploadedFile("story_b.png", b"file_b", content_type="image/png")
        image_file_c = SimpleUploadedFile("story_c.png", b"file_c", content_type="image/png")
        image_file_a = SimpleUploadedFile("story_a.png", b"file_a", content_type="image/png")

        # Friend's active story
        story_b = Story.objects.create(
            user=self.user_b,
            media=image_file_b,
            media_type="image/png",
            expires_at=timezone.now() + timedelta(hours=12)
        )
        # Stranger's active story
        Story.objects.create(
            user=self.user_c,
            media=image_file_c,
            media_type="image/png",
            expires_at=timezone.now() + timedelta(hours=12)
        )
        # Own story
        Story.objects.create(
            user=self.user_a,
            media=image_file_a,
            media_type="image/png",
            expires_at=timezone.now() + timedelta(hours=12)
        )

        response = self.client.get(self.friend_stories_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(story_b.id))
        self.assertEqual(response.data['results'][0]['user']['id'], str(self.user_b.id))

    def test_list_friend_stories_excludes_expired_by_default(self):
        image_file_active = SimpleUploadedFile("active.png", b"active", content_type="image/png")
        image_file_expired = SimpleUploadedFile("expired.png", b"expired", content_type="image/png")

        # Active story
        active_story = Story.objects.create(
            user=self.user_b,
            media=image_file_active,
            media_type="image/png",
            expires_at=timezone.now() + timedelta(hours=5)
        )
        # Expired story
        Story.objects.create(
            user=self.user_b,
            media=image_file_expired,
            media_type="image/png",
            expires_at=timezone.now() - timedelta(hours=2)
        )

        # Default: excludes expired
        response = self.client.get(self.friend_stories_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(active_story.id))

        # include_expired=true: returns both
        response_all = self.client.get(f"{self.friend_stories_url}?include_expired=true")
        self.assertEqual(response_all.status_code, status.HTTP_200_OK)
        self.assertEqual(response_all.data['count'], 2)

    def test_list_friend_stories_excludes_blocked_users(self):
        image_file = SimpleUploadedFile("story_b.png", b"content", content_type="image/png")
        Story.objects.create(
            user=self.user_b,
            media=image_file,
            media_type="image/png",
            expires_at=timezone.now() + timedelta(hours=10)
        )

        # Block user B
        Friendship.objects.filter(sender=self.user_a, receiver=self.user_b).update(
            status=Friendship.FriendshipStatus.BLOCKED
        )

        response = self.client.get(self.friend_stories_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)

    def test_list_friend_stories_unauthenticated(self):
        self.client.force_authenticate(user=None)
        response = self.client.get(self.friend_stories_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_friend_can_retrieve_story_detail_but_not_delete(self):
        image_file = SimpleUploadedFile("story_b.png", b"content", content_type="image/png")
        story_b = Story.objects.create(
            user=self.user_b,
            media=image_file,
            media_type="image/png",
            expires_at=timezone.now() + timedelta(hours=10)
        )

        detail_url = reverse('story-detail', kwargs={'pk': story_b.id})

        # Friend can retrieve story detail
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(story_b.id))

        # Friend cannot delete story
        del_response = self.client.delete(detail_url)
        self.assertEqual(del_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Story.objects.filter(id=story_b.id).exists())

        # Stranger cannot retrieve story detail
        self.client.force_authenticate(user=self.user_c)
        stranger_response = self.client.get(detail_url)
        self.assertEqual(stranger_response.status_code, status.HTTP_404_NOT_FOUND)


class PostLikesAndCommentsAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="author@example.com",
            password="password123",
            username="author"
        )
        self.other_user = User.objects.create_user(
            email="commenter@example.com",
            password="password123",
            username="commenter"
        )
        self.post = Post.objects.create(
            user=self.user,
            caption="Hello social world!"
        )
        self.client.force_authenticate(user=self.other_user)

    def test_like_and_unlike_post_by_post_id(self):
        like_url = reverse('post-like', kwargs={'pk': self.post.id})

        # Like
        response = self.client.post(like_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], "Post liked.")
        self.post.refresh_from_db()
        self.assertEqual(self.post.like_count, 1)

        # Unlike
        response = self.client.post(like_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], "Post unliked.")
        self.post.refresh_from_db()
        self.assertEqual(self.post.like_count, 0)

    def test_like_post_by_group_post_id(self):
        from apps.groups.models import Group, GroupPost
        group = Group.objects.create(name="Community", owner=self.user)
        group_post = GroupPost.objects.create(group=group, post=self.post, is_approved=True)

        like_url = reverse('post-like', kwargs={'pk': group_post.id})
        response = self.client.post(like_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], "Post liked.")
        self.post.refresh_from_db()
        self.assertEqual(self.post.like_count, 1)

    def test_like_non_existent_post(self):
        random_id = uuid.uuid4()
        like_url = reverse('post-like', kwargs={'pk': random_id})
        response = self.client.post(like_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_comment_on_post_by_post_id(self):
        comment_url = reverse('post-comment', kwargs={'pk': self.post.id})
        response = self.client.post(comment_url, {"content": "Great post!"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['content'], "Great post!")
        self.assertTrue(response.data['is_owner'])
        self.post.refresh_from_db()
        self.assertEqual(self.post.comment_count, 1)

        # List comments as commenter
        list_response = self.client.get(comment_url)
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data['count'], 1)
        self.assertTrue(list_response.data['results'][0]['is_owner'])

        # List comments as post author (not the comment author)
        self.client.force_authenticate(user=self.user)
        list_resp_author = self.client.get(comment_url)
        self.assertEqual(list_resp_author.status_code, status.HTTP_200_OK)
        self.assertFalse(list_resp_author.data['results'][0]['is_owner'])

    def test_comment_on_post_by_group_post_id(self):
        from apps.groups.models import Group, GroupPost
        group = Group.objects.create(name="Community", owner=self.user)
        group_post = GroupPost.objects.create(group=group, post=self.post, is_approved=True)

        comment_url = reverse('post-comment', kwargs={'pk': group_post.id})
        response = self.client.post(comment_url, {"content": "Group comment!"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['content'], "Group comment!")
        self.post.refresh_from_db()
        self.assertEqual(self.post.comment_count, 1)

    def test_comment_on_non_existent_post_returns_404(self):
        random_id = uuid.uuid4()
        comment_url = reverse('post-comment', kwargs={'pk': random_id})
        response = self.client.post(comment_url, {"content": "Ghost comment!"})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_comment_reply(self):
        comment_url = reverse('post-comment', kwargs={'pk': self.post.id})
        comment_res = self.client.post(comment_url, {"content": "First comment"})
        comment_id = comment_res.data['id']

        reply_url = reverse('comment-reply', kwargs={'pk': comment_id})
        reply_res = self.client.post(reply_url, {"content": "Reply to first comment"})
        self.assertEqual(reply_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reply_res.data['content'], "Reply to first comment")
        self.assertEqual(str(reply_res.data['parent']), str(comment_id))
        self.assertTrue(reply_res.data['is_owner'])
        self.post.refresh_from_db()
        self.assertEqual(self.post.comment_count, 2)

        # List replies as commenter (reply author)
        list_replies_res = self.client.get(reply_url)
        self.assertEqual(list_replies_res.status_code, status.HTTP_200_OK)
        self.assertTrue(list_replies_res.data['results'][0]['is_owner'])

        # List replies as author (not reply author)
        self.client.force_authenticate(user=self.user)
        list_replies_author = self.client.get(reply_url)
        self.assertEqual(list_replies_author.status_code, status.HTTP_200_OK)
        self.assertFalse(list_replies_author.data['results'][0]['is_owner'])

        # Non-existent reply target
        random_id = uuid.uuid4()
        bad_reply_url = reverse('comment-reply', kwargs={'pk': random_id})
        bad_res = self.client.post(bad_reply_url, {"content": "Bad reply"})
        self.assertEqual(bad_res.status_code, status.HTTP_404_NOT_FOUND)

    def test_post_and_comment_is_owner_flag(self):
        # Post detail for author vs non-author
        detail_url = reverse('post-detail', kwargs={'pk': self.post.id})

        self.client.force_authenticate(user=self.user)
        res_author = self.client.get(detail_url)
        self.assertEqual(res_author.status_code, status.HTTP_200_OK)
        self.assertTrue(res_author.data['is_owner'])

        self.client.force_authenticate(user=self.other_user)
        res_other = self.client.get(detail_url)
        self.assertEqual(res_other.status_code, status.HTTP_200_OK)
        self.assertFalse(res_other.data['is_owner'])

        # Post list
        list_url = reverse('post-list-create')
        res_list = self.client.get(list_url)
        self.assertEqual(res_list.status_code, status.HTTP_200_OK)
        found_post = next((p for p in res_list.data['results'] if p['id'] == str(self.post.id)), None)
        self.assertIsNotNone(found_post)
        self.assertFalse(found_post['is_owner'])

        self.client.force_authenticate(user=self.user)
        res_list_author = self.client.get(list_url)
        found_post_author = next((p for p in res_list_author.data['results'] if p['id'] == str(self.post.id)), None)
        self.assertIsNotNone(found_post_author)
        self.assertTrue(found_post_author['is_owner'])

    def test_delete_comment_by_comment_author(self):
        comment = Comment.objects.create(post=self.post, user=self.other_user, content="To be deleted")
        self.post.comment_count = 1
        self.post.save()

        self.client.force_authenticate(user=self.other_user)
        url = reverse('comment-detail', kwargs={'pk': comment.id})
        res = self.client.delete(url)
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Comment.objects.filter(id=comment.id).exists())
        self.post.refresh_from_db()
        self.assertEqual(self.post.comment_count, 0)

    def test_delete_comment_by_post_author(self):
        comment = Comment.objects.create(post=self.post, user=self.other_user, content="Moderated comment")
        self.post.comment_count = 1
        self.post.save()

        self.client.force_authenticate(user=self.user)
        url = reverse('comment-detail', kwargs={'pk': comment.id})
        res = self.client.delete(url)
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Comment.objects.filter(id=comment.id).exists())
        self.post.refresh_from_db()
        self.assertEqual(self.post.comment_count, 0)

    def test_delete_comment_permission_denied_for_stranger(self):
        stranger = User.objects.create_user(email="stranger_comment@example.com", password="password123")
        comment = Comment.objects.create(post=self.post, user=self.other_user, content="Safe comment")

        self.client.force_authenticate(user=stranger)
        url = reverse('comment-detail', kwargs={'pk': comment.id})
        res = self.client.delete(url)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Comment.objects.filter(id=comment.id).exists())

    def test_delete_comment_cascades_replies_and_updates_count(self):
        parent = Comment.objects.create(post=self.post, user=self.other_user, content="Parent comment")
        reply1 = Comment.objects.create(post=self.post, user=self.user, parent=parent, content="Reply 1")
        reply2 = Comment.objects.create(post=self.post, user=self.other_user, parent=parent, content="Reply 2")
        self.post.comment_count = 3
        self.post.save()

        # Delete reply only
        self.client.force_authenticate(user=self.user)
        reply_url = reverse('comment-detail', kwargs={'pk': reply1.id})
        res = self.client.delete(reply_url)
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Comment.objects.filter(id=reply1.id).exists())
        self.post.refresh_from_db()
        self.assertEqual(self.post.comment_count, 2)

        # Delete parent comment
        self.client.force_authenticate(user=self.other_user)
        parent_url = reverse('comment-detail', kwargs={'pk': parent.id})
        res2 = self.client.delete(parent_url)
        self.assertEqual(res2.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Comment.objects.filter(id=parent.id).exists())
        self.assertFalse(Comment.objects.filter(id=reply2.id).exists())
        self.post.refresh_from_db()
        self.assertEqual(self.post.comment_count, 0)

    def test_delete_comment_in_group_by_group_owner_or_admin(self):
        from apps.groups.models import Group, GroupPost, GroupMembership, MembershipRole
        group_owner = User.objects.create_user(email="grp_owner@example.com", password="password123")
        group_admin = User.objects.create_user(email="grp_admin@example.com", password="password123")
        group = Group.objects.create(name="Moderated Group", owner=group_owner)
        GroupMembership.objects.create(group=group, user=group_owner, role=MembershipRole.OWNER)
        GroupMembership.objects.create(group=group, user=group_admin, role=MembershipRole.ADMIN)

        GroupPost.objects.create(group=group, post=self.post, is_approved=True)
        comment = Comment.objects.create(post=self.post, user=self.other_user, content="Spam comment", is_anonymous=True)
        self.post.comment_count = 1
        self.post.save()

        # Group admin can delete
        self.client.force_authenticate(user=group_admin)
        url = reverse('comment-detail', kwargs={'pk': comment.id})
        res = self.client.delete(url)
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Comment.objects.filter(id=comment.id).exists())

    def test_delete_post_in_group_by_group_owner_or_admin(self):
        from apps.groups.models import Group, GroupPost, GroupMembership, MembershipRole
        group_owner = User.objects.create_user(email="post_grp_owner@example.com", password="password123")
        group_admin = User.objects.create_user(email="post_grp_admin@example.com", password="password123")
        regular_member = User.objects.create_user(email="post_grp_member@example.com", password="password123")
        group = Group.objects.create(name="Moderated Posts Group", owner=group_owner)
        GroupMembership.objects.create(group=group, user=group_owner, role=MembershipRole.OWNER)
        GroupMembership.objects.create(group=group, user=group_admin, role=MembershipRole.ADMIN)
        GroupMembership.objects.create(group=group, user=regular_member, role=MembershipRole.MEMBER)

        GroupPost.objects.create(group=group, post=self.post, is_approved=True)
        url = reverse('post-detail', kwargs={'pk': self.post.id})

        # Regular member cannot delete someone else's group post
        self.client.force_authenticate(user=regular_member)
        get_member = self.client.get(url)
        self.assertFalse(get_member.data['is_group_admin'])
        self.assertFalse(get_member.data['can_delete'])
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_403_FORBIDDEN)

        # Group admin cannot edit someone else's post, but CAN delete it
        self.client.force_authenticate(user=group_admin)
        get_admin = self.client.get(url)
        self.assertTrue(get_admin.data['is_group_admin'])
        self.assertTrue(get_admin.data['can_delete'])
        self.assertEqual(self.client.patch(url, {"caption": "Tamper"}).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Post.objects.filter(id=self.post.id).exists())


class PostListFilterAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="me@example.com",
            password="password123",
            username="me"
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

        from apps.friends.models import Friendship
        Friendship.objects.create(
            sender=self.user,
            receiver=self.friend,
            status=Friendship.FriendshipStatus.ACCEPTED
        )

        self.my_post = Post.objects.create(user=self.user, caption="My Post")
        self.friend_post = Post.objects.create(user=self.friend, caption="Friend Post")
        self.stranger_post = Post.objects.create(user=self.stranger, caption="Stranger Post")

        # Create a group and group posts for user and friend
        from apps.groups.models import Group, GroupPost
        self.group = Group.objects.create(name="Support Group", owner=self.user)
        self.my_group_post_obj = Post.objects.create(user=self.user, caption="My Group Post")
        GroupPost.objects.create(group=self.group, post=self.my_group_post_obj, is_approved=True)

        self.friend_group_post_obj = Post.objects.create(user=self.friend, caption="Friend Group Post")
        GroupPost.objects.create(group=self.group, post=self.friend_group_post_obj, is_approved=True)

        self.posts_url = reverse('post-list-create')
        self.client.force_authenticate(user=self.user)

    def test_list_friend_posts(self):
        response = self.client.get(f"{self.posts_url}?is_friend=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        post_ids = [p['id'] for p in response.data['results']]
        self.assertIn(str(self.friend_post.id), post_ids)
        self.assertNotIn(str(self.my_post.id), post_ids)
        self.assertNotIn(str(self.stranger_post.id), post_ids)
        self.assertNotIn(str(self.friend_group_post_obj.id), post_ids)
        self.assertNotIn(str(self.my_group_post_obj.id), post_ids)

    def test_list_my_posts(self):
        response = self.client.get(f"{self.posts_url}?is_self=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        post_ids = [p['id'] for p in response.data['results']]
        self.assertIn(str(self.my_post.id), post_ids)
        self.assertNotIn(str(self.friend_post.id), post_ids)
        self.assertNotIn(str(self.stranger_post.id), post_ids)
        self.assertNotIn(str(self.my_group_post_obj.id), post_ids)
        self.assertNotIn(str(self.friend_group_post_obj.id), post_ids)

    def test_list_global_posts(self):
        response = self.client.get(self.posts_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        post_ids = [p['id'] for p in response.data['results']]
        self.assertIn(str(self.my_post.id), post_ids)
        self.assertIn(str(self.friend_post.id), post_ids)
        self.assertIn(str(self.stranger_post.id), post_ids)
        self.assertNotIn(str(self.my_group_post_obj.id), post_ids)
        self.assertNotIn(str(self.friend_group_post_obj.id), post_ids)


class SocialBlockIsolationAPITest(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            email="usera_soc@example.com",
            password="password123",
            username="usera_soc"
        )
        self.user_b = User.objects.create_user(
            email="userb_soc@example.com",
            password="password123",
            username="userb_soc"
        )
        self.post_a = Post.objects.create(user=self.user_a, caption="User A Post")
        self.post_b = Post.objects.create(user=self.user_b, caption="User B Post")

        from apps.friends.services.friends import block_user
        block_user(self.user_a, self.user_b)
        self.posts_url = reverse('post-list-create')

    def test_blocked_posts_hidden_from_feeds(self):
        # User A's feed should not contain User B's post
        self.client.force_authenticate(user=self.user_a)
        res_a = self.client.get(self.posts_url)
        self.assertEqual(res_a.status_code, status.HTTP_200_OK)
        ids_a = [p['id'] for p in res_a.data['results']]
        self.assertIn(str(self.post_a.id), ids_a)
        self.assertNotIn(str(self.post_b.id), ids_a)

        # User B's feed should not contain User A's post
        self.client.force_authenticate(user=self.user_b)
        res_b = self.client.get(self.posts_url)
        self.assertEqual(res_b.status_code, status.HTTP_200_OK)
        ids_b = [p['id'] for p in res_b.data['results']]
        self.assertIn(str(self.post_b.id), ids_b)
        self.assertNotIn(str(self.post_a.id), ids_b)

    def test_blocked_user_cannot_view_post_detail(self):
        self.client.force_authenticate(user=self.user_b)
        res = self.client.get(reverse('post-detail', kwargs={'pk': self.post_a.id}))
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.user_a)
        res = self.client.get(reverse('post-detail', kwargs={'pk': self.post_b.id}))
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_blocked_user_cannot_like_or_comment(self):
        self.client.force_authenticate(user=self.user_b)
        like_resp = self.client.post(reverse('post-like', kwargs={'pk': self.post_a.id}))
        self.assertEqual(like_resp.status_code, status.HTTP_404_NOT_FOUND)

        comment_resp = self.client.post(reverse('post-comment', kwargs={'pk': self.post_a.id}), {
            "content": "Nice post!"
        })
        self.assertEqual(comment_resp.status_code, status.HTTP_404_NOT_FOUND)


