from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from apps.main.models import Report

User = get_user_model()

class ReportAPITest(APITestCase):
    def setUp(self):
        self.reporter = User.objects.create_user(
            email="reporter@example.com",
            password="testpassword123",
            role="user"
        )
        self.reported_user = User.objects.create_user(
            email="reported@example.com",
            password="testpassword123",
            role="coach"
        )
        self.reports_url = reverse('report-create')

    def test_unauthenticated_cannot_report(self):
        response = self.client.post(self.reports_url, {
            "reported_user_id": str(self.reported_user.id),
            "reason": "Harassment"
        })
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_report_success(self):
        self.client.force_authenticate(user=self.reporter)
        response = self.client.post(self.reports_url, {
            "reported_user_id": str(self.reported_user.id),
            "reason": "Harassment",
            "details": "Sent inappropriate messages."
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['reason'], "Harassment")
        self.assertEqual(response.data['reported_user']['id'], self.reported_user.id)
        self.assertEqual(response.data['target_source'], "USER")
        self.assertEqual(response.data['target_id'], str(self.reported_user.id))
        self.assertEqual(response.data['status'], "PENDING")

        # Verify database record defaults target_source to USER and target_id to user ID
        report = Report.objects.get(
            reporter=self.reporter,
            reported_user=self.reported_user,
            reason="Harassment"
        )
        self.assertEqual(report.target_source, "USER")
        self.assertEqual(report.target_id, str(self.reported_user.id))

    def test_cannot_report_self(self):
        self.client.force_authenticate(user=self.reporter)
        response = self.client.post(self.reports_url, {
            "reported_user_id": str(self.reporter.id),
            "reason": "Self-reporting"
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_report_with_target_source_and_id_for_post(self):
        from apps.social.models import Post
        post = Post.objects.create(user=self.reported_user, caption="Inappropriate post")

        self.client.force_authenticate(user=self.reporter)
        response = self.client.post(self.reports_url, {
            "target_source": "POST",
            "target_id": str(post.id),
            "reason": "Inappropriate content",
            "details": "Post contains prohibited language."
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['target_source'], "POST")
        self.assertEqual(response.data['target_id'], str(post.id))
        self.assertEqual(response.data['reported_user']['id'], self.reported_user.id)

        report = Report.objects.get(id=response.data['id'])
        self.assertEqual(report.target_source, "POST")
        self.assertEqual(report.target_id, str(post.id))
        self.assertEqual(report.reported_user, self.reported_user)

    def test_create_report_with_target_source_and_id_for_comment(self):
        from apps.social.models import Post, Comment
        post = Post.objects.create(user=self.reporter, caption="Parent post")
        comment = Comment.objects.create(post=post, user=self.reported_user, content="Abusive comment")

        self.client.force_authenticate(user=self.reporter)
        response = self.client.post(self.reports_url, {
            "target_source": "COMMENT",
            "target_id": str(comment.id),
            "reason": "Abusive comment"
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['target_source'], "COMMENT")
        self.assertEqual(response.data['target_id'], str(comment.id))
        self.assertEqual(response.data['reported_user']['id'], self.reported_user.id)

    def test_create_report_with_target_source_user(self):
        self.client.force_authenticate(user=self.reporter)
        response = self.client.post(self.reports_url, {
            "target_source": "COACH",
            "target_id": str(self.reported_user.id),
            "reason": "Unprofessional conduct"
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['target_source'], "COACH")
        self.assertEqual(response.data['target_id'], str(self.reported_user.id))
        self.assertEqual(response.data['reported_user']['id'], self.reported_user.id)

    def test_cannot_report_self_via_target_id(self):
        self.client.force_authenticate(user=self.reporter)
        response = self.client.post(self.reports_url, {
            "target_source": "USER",
            "target_id": str(self.reporter.id),
            "reason": "Self-reporting"
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class PolicyAPITest(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="testpassword123",
            role=User.Roles.ADMIN,
            is_staff=True
        )
        self.regular_user = User.objects.create_user(
            email="user@example.com",
            password="testpassword123",
            role=User.Roles.USER
        )
        self.privacy_policy_get_url = reverse('policy-detail', kwargs={'policy_type': 'privacy'})
        self.privacy_policy_post_url = reverse('dashboard-policy-update', kwargs={'policy_type': 'privacy'})

    def test_get_policy_not_found(self):
        response = self.client.get(self.privacy_policy_get_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_policy_invalid_type(self):
        invalid_url = reverse('policy-detail', kwargs={'policy_type': 'invalid_type_123'})
        response = self.client.get(invalid_url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

    def test_get_policy_success(self):
        from apps.main.models import Policy
        Policy.objects.create(type=Policy.PolicyType.PRIVACY, content="Our Privacy Policy")
        
        response = self.client.get(self.privacy_policy_get_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['type'], Policy.PolicyType.PRIVACY)
        self.assertEqual(response.data['content'], "Our Privacy Policy")

    def test_post_policy_unauthenticated_forbidden(self):
        response = self.client.post(self.privacy_policy_post_url, {"content": "New Privacy Policy"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_post_policy_non_admin_forbidden(self):
        self.client.force_authenticate(user=self.regular_user)
        response = self.client.post(self.privacy_policy_post_url, {"content": "New Privacy Policy"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_post_policy_invalid_type(self):
        self.client.force_authenticate(user=self.admin)
        invalid_url = reverse('dashboard-policy-update', kwargs={'policy_type': 'invalid_type_123'})
        response = self.client.post(invalid_url, {"content": "New Privacy Policy"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_post_policy_invalid_payload(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.privacy_policy_post_url, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_post_policy_create_success(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.privacy_policy_post_url, {"content": "New Privacy Policy Content"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['content'], "New Privacy Policy Content")
        self.assertEqual(response.data['type'], 'PRIVACY')

    def test_post_policy_update_success(self):
        from apps.main.models import Policy
        Policy.objects.create(type=Policy.PolicyType.PRIVACY, content="Old Privacy Content")
        
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.privacy_policy_post_url, {"content": "Updated Privacy Content"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['content'], "Updated Privacy Content")
        
        # Verify db updated
        policy = Policy.objects.get(type=Policy.PolicyType.PRIVACY)
        self.assertEqual(policy.content, "Updated Privacy Content")

    def test_get_all_policies_public_list(self):
        from apps.main.models import Policy
        Policy.objects.create(type=Policy.PolicyType.PRIVACY, content="Privacy Content")
        Policy.objects.create(type=Policy.PolicyType.TERMS, content="Terms Content")

        list_url = reverse('policy-list')
        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        types = [p['type'] for p in response.data]
        self.assertIn(Policy.PolicyType.PRIVACY, types)
        self.assertIn(Policy.PolicyType.TERMS, types)

    def test_dashboard_get_policy_detail(self):
        from apps.main.models import Policy
        Policy.objects.create(type=Policy.PolicyType.PRIVACY, content="Dashboard Privacy Content")

        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.privacy_policy_post_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['type'], Policy.PolicyType.PRIVACY)
        self.assertEqual(response.data['content'], "Dashboard Privacy Content")

    def test_dashboard_get_all_policies_list(self):
        from apps.main.models import Policy
        Policy.objects.create(type=Policy.PolicyType.PRIVACY, content="Privacy Content")
        Policy.objects.create(type=Policy.PolicyType.TERMS, content="Terms Content")

        dashboard_list_url = reverse('dashboard-policies-list')

        # Unauthorized
        response = self.client.get(dashboard_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # Non-admin forbidden
        self.client.force_authenticate(user=self.regular_user)
        response = self.client.get(dashboard_list_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin success
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(dashboard_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)


class AppVerificationAPITest(APITestCase):
    def setUp(self):
        from apps.main.models import AppVerification
        self.AppVerification = AppVerification
        self.AppVerification.objects.all().delete()
        self.assetlinks_url = reverse('assetlinks-json')
        self.apple_wellknown_url = reverse('apple-app-site-association')

    def test_get_android_assetlinks_default(self):
        response = self.client.get(self.assetlinks_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/json')
        self.assertIsInstance(response.data, list)
        self.assertEqual(len(response.data), 1)
        item = response.data[0]
        self.assertEqual(item['relation'], ["delegate_permission/common.handle_all_urls"])
        self.assertEqual(item['target']['namespace'], "android_app")
        self.assertEqual(item['target']['package_name'], "com.example.newproject")
        self.assertIn("C0:7B:6F:93:BD:E7:B9:8F:1F:56:FF:A5:DD:87:82:4A:D2:C5:ED:EC:0B:47:D0:56:51:34:48:1B:04:01:DE:2E", item['target']['sha256_cert_fingerprints'])

    def test_get_android_assetlinks_from_model(self):
        self.AppVerification.objects.create(
            platform=self.AppVerification.Platform.ANDROID,
            name="Custom Android App",
            package_name="com.custom.app",
            fingerprints="AA:BB:CC:DD\nEE:FF:00:11",
            relation="delegate_permission/common.handle_all_urls",
            is_active=True
        )

        response = self.client.get(self.assetlinks_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        item = response.data[0]
        self.assertEqual(item['target']['package_name'], "com.custom.app")
        self.assertEqual(item['target']['sha256_cert_fingerprints'], ["AA:BB:CC:DD", "EE:FF:00:11"])

    def test_get_android_assetlinks_raw_json(self):
        custom_json = [{
            "relation": ["delegate_permission/custom"],
            "target": {"namespace": "android_app", "package_name": "com.raw.json"}
        }]
        self.AppVerification.objects.create(
            platform=self.AppVerification.Platform.ANDROID,
            name="Raw JSON App",
            raw_json=custom_json,
            is_active=True
        )

        response = self.client.get(self.assetlinks_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, custom_json)

    def test_get_ios_apple_app_site_association_default(self):
        response = self.client.get(self.apple_wellknown_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/json')
        self.assertIn("applinks", response.data)
        self.assertIn("details", response.data["applinks"])
        self.assertIn("webcredentials", response.data)

    def test_get_ios_apple_app_site_association_from_model(self):
        self.AppVerification.objects.create(
            platform=self.AppVerification.Platform.IOS,
            name="Custom iOS App",
            package_name="com.custom.iosapp",
            team_id="MYTEAMID12",
            paths="*,/invite/*",
            is_active=True
        )

        response = self.client.get(self.apple_wellknown_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["applinks"]["details"][0]["appID"], "MYTEAMID12.com.custom.iosapp")
        self.assertEqual(response.data["applinks"]["details"][0]["paths"], ["*", "/invite/*"])
        self.assertEqual(response.data["webcredentials"]["apps"], ["MYTEAMID12.com.custom.iosapp"])

    def test_inactive_record_ignored(self):
        self.AppVerification.objects.create(
            platform=self.AppVerification.Platform.ANDROID,
            name="Inactive App",
            package_name="com.inactive.app",
            fingerprints="11:22:33:44",
            is_active=False
        )

        response = self.client.get(self.assetlinks_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should fall back to default because no active records exist
        self.assertEqual(response.data[0]['target']['package_name'], "com.example.newproject")

    def test_admin_registration(self):
        from django.contrib import admin
        self.assertIn(self.AppVerification, admin.site._registry)


class UserAndCoachNotificationAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="regular_user@example.com",
            password="testpassword123",
            role="user"
        )
        self.coach = User.objects.create_user(
            email="coach_user@example.com",
            password="testpassword123",
            role="coach"
        )
        self.other_user = User.objects.create_user(
            email="other_user@example.com",
            password="testpassword123",
            role="user"
        )

        from apps.main.models import Notification
        self.Notification = Notification

        # Create notifications for self.user
        self.notif1 = self.Notification.objects.create(
            user=self.user,
            title="Welcome to Pearl",
            body="Thanks for joining Coach Pearl!",
            type="PUSH",
            is_read=False
        )
        self.notif2 = self.Notification.objects.create(
            user=self.user,
            title="Session Reminder",
            body="Your coaching session starts in 1 hour.",
            type="SESSION",
            is_read=True
        )

        # Create notification for self.coach
        self.coach_notif = self.Notification.objects.create(
            user=self.coach,
            title="New Booking Request",
            body="A client has booked a session with you.",
            type="SESSION",
            is_read=False
        )

        # Create notification for self.other_user
        self.other_notif = self.Notification.objects.create(
            user=self.other_user,
            title="Private Notif",
            body="Secret content",
            type="PUSH",
            is_read=False
        )

        self.list_url = reverse('app-notifications-list')
        self.unread_url = reverse('app-notifications-unread-count')
        self.mark_read_url = reverse('app-notifications-bulk-mark-read')
        self.bulk_delete_url = reverse('app-notifications-bulk-delete')

    def test_unauthenticated_access_denied(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_lists_only_own_notifications(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item['id'] for item in response.data['results']]
        self.assertIn(str(self.notif1.id), ids)
        self.assertIn(str(self.notif2.id), ids)
        self.assertNotIn(str(self.coach_notif.id), ids)
        self.assertNotIn(str(self.other_notif.id), ids)

    def test_coach_lists_only_own_notifications_via_coach_route(self):
        self.client.force_authenticate(user=self.coach)
        coach_url = reverse('coach-notifications-list')
        response = self.client.get(coach_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(self.coach_notif.id))
        self.assertEqual(response.data['results'][0]['title'], "New Booking Request")

    def test_filter_notifications_by_is_read_and_type(self):
        self.client.force_authenticate(user=self.user)

        # Filter unread
        res_unread = self.client.get(self.list_url, {'is_read': 'false'})
        self.assertEqual(res_unread.status_code, status.HTTP_200_OK)
        self.assertEqual(res_unread.data['count'], 1)
        self.assertEqual(res_unread.data['results'][0]['id'], str(self.notif1.id))

        # Filter read
        res_read = self.client.get(self.list_url, {'is_read': 'true'})
        self.assertEqual(res_read.status_code, status.HTTP_200_OK)
        self.assertEqual(res_read.data['count'], 1)
        self.assertEqual(res_read.data['results'][0]['id'], str(self.notif2.id))

        # Filter by type
        res_type = self.client.get(self.list_url, {'type': 'SESSION'})
        self.assertEqual(res_type.status_code, status.HTTP_200_OK)
        self.assertEqual(res_type.data['count'], 1)
        self.assertEqual(res_type.data['results'][0]['id'], str(self.notif2.id))

    def test_search_notifications(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.list_url, {'search': 'Welcome'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(self.notif1.id))

    def test_unread_count_endpoint(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.unread_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['unread_count'], 1)

    def test_notification_detail_and_permission_isolation(self):
        self.client.force_authenticate(user=self.user)
        detail_url = reverse('app-notifications-detail', kwargs={'pk': str(self.notif1.id)})
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], "Welcome to Pearl")
        self.assertEqual(response.data['message'], "Thanks for joining Coach Pearl!")

        # Trying to access someone else's notification returns 404
        other_detail_url = reverse('app-notifications-detail', kwargs={'pk': str(self.other_notif.id)})
        response_other = self.client.get(other_detail_url)
        self.assertEqual(response_other.status_code, status.HTTP_404_NOT_FOUND)

    def test_mark_single_notification_as_read(self):
        self.client.force_authenticate(user=self.user)
        read_url = reverse('app-notifications-mark-read', kwargs={'pk': str(self.notif1.id)})
        response = self.client.patch(read_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_read'])

        self.notif1.refresh_from_db()
        self.assertTrue(self.notif1.is_read)

    def test_bulk_mark_notifications_as_read(self):
        self.client.force_authenticate(user=self.user)
        payload = {"mark_all": True}
        response = self.client.post(self.mark_read_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['marked_read_count'], 1)
        self.assertEqual(response.data['unread_count'], 0)

        self.notif1.refresh_from_db()
        self.assertTrue(self.notif1.is_read)

    def test_delete_notification(self):
        self.client.force_authenticate(user=self.user)
        detail_url = reverse('app-notifications-detail', kwargs={'pk': str(self.notif1.id)})
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(self.Notification.objects.filter(id=self.notif1.id).exists())

    def test_bulk_delete_notifications(self):
        self.client.force_authenticate(user=self.user)
        payload = {"notification_ids": [str(self.notif1.id), str(self.notif2.id)]}
        response = self.client.post(self.bulk_delete_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['deleted_count'], 2)
        self.assertFalse(self.Notification.objects.filter(id=self.notif1.id).exists())
        self.assertFalse(self.Notification.objects.filter(id=self.notif2.id).exists())


