import datetime
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status
from apps.ai.models import (
    DailyWisdomQuote,
    MilestoneDay,
    AIPersonalitySetting,
    AIQuickSetting,
    AITriggerLog
)

User = get_user_model()


class AIViewsTestCase(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@example.com',
            password='password123',
            role='admin'
        )
        self.regular_user = User.objects.create_user(
            email='user@example.com',
            password='password123',
            role='user'
        )

    def test_unauthenticated_access_rejected(self):
        url = reverse('ai-stats-overview')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_admin_access_rejected(self):
        self.client.force_authenticate(user=self.regular_user)
        url = reverse('ai-stats-overview')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_get_stats_overview(self):
        self.client.force_authenticate(user=self.admin_user)
        AITriggerLog.objects.create(trigger_type='test', is_success=True, response_time_seconds=1.2)

        url = reverse('ai-stats-overview')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('ai_triggers_today', response.data)
        self.assertIn('success_rate', response.data)
        self.assertIn('active_rules', response.data)
        self.assertIn('average_response_time', response.data)

    def test_personality_settings_get_and_patch(self):
        self.client.force_authenticate(user=self.admin_user)
        url = reverse('ai-personality-settings')

        # GET
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['tone'], 'Empathetic')
        self.assertEqual(response.data['empathy_level'], 80)

        # PATCH
        patch_payload = {
            'tone': 'Professional',
            'empathy_level': 90,
            'custom_instructions': 'Always offer actionable advice.'
        }
        response = self.client.patch(url, data=patch_payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['tone'], 'Professional')
        self.assertEqual(response.data['empathy_level'], 90)
        self.assertEqual(response.data['custom_instructions'], 'Always offer actionable advice.')

        # Invalid empathy level
        response = self.client.patch(url, data={'empathy_level': 150}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_quick_settings_get_and_patch(self):
        self.client.force_authenticate(user=self.admin_user)
        url = reverse('ai-quick-settings')

        # GET
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['daily_wisdom'])
        self.assertTrue(response.data['follow_up_milestone_messages'])
        self.assertTrue(response.data['emotional_detection'])
        self.assertEqual(response.data['daily_wisdom_source'], 'MANUAL')

        # PATCH
        patch_payload = {
            'daily_wisdom_source': 'AI_MODE',
            'emotional_detection': False
        }
        response = self.client.patch(url, data=patch_payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['daily_wisdom_source'], 'AI_MODE')
        self.assertFalse(response.data['emotional_detection'])

    def test_daily_wisdom_quotes_crud(self):
        self.client.force_authenticate(user=self.admin_user)
        list_url = reverse('ai-daily-wisdom-list-create')

        # POST
        payload = {
            'date': '2026-06-26',
            'quote': 'Begin where you are. Use what you have. Do what you can.'
        }
        response = self.client.post(list_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        quote_id = response.data['id']
        self.assertEqual(response.data['date'], '2026-06-26')
        self.assertEqual(response.data['quote'], payload['quote'])

        # GET
        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(len(response.data['results']), 1)

        # DELETE
        del_url = reverse('ai-daily-wisdom-delete', kwargs={'pk': quote_id})
        response = self.client.delete(del_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(DailyWisdomQuote.objects.count(), 0)

        # DELETE non-existent
        response = self.client.delete(del_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_milestone_days_crud(self):
        self.client.force_authenticate(user=self.admin_user)
        list_url = reverse('ai-milestones-list-create')

        # POST
        payload = {
            'day': 3,
            'quote': 'Three days of progress is a huge achievement.'
        }
        response = self.client.post(list_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        milestone_id = response.data['id']
        self.assertEqual(response.data['day'], 3)

        # GET
        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(len(response.data['results']), 1)

        # DELETE
        del_url = reverse('ai-milestones-delete', kwargs={'pk': milestone_id})
        response = self.client.delete(del_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(MilestoneDay.objects.count(), 0)

    def test_control_panel_overview(self):
        self.client.force_authenticate(user=self.admin_user)
        url = reverse('ai-control-panel-overview')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('stats', response.data)
        self.assertIn('personality_settings', response.data)
        self.assertIn('quick_settings', response.data)
        self.assertIn('daily_wisdom_quotes', response.data)
        self.assertIn('milestone_days', response.data)

    def test_trigger_log_create(self):
        self.client.force_authenticate(user=self.admin_user)
        url = reverse('ai-triggers-log')
        payload = {
            'trigger_type': 'chat_response',
            'is_success': True,
            'response_time_seconds': 1.15,
            'metadata': {'tokens': 120}
        }
        response = self.client.post(url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['trigger_type'], 'chat_response')
        self.assertEqual(response.data['response_time_seconds'], 1.15)

    def test_ai_reports_list_and_detail_views(self):
        from apps.ai.models import AIReport
        from apps.user.models import UserProfile
        UserProfile.objects.create(user=self.regular_user, full_name="John Doe", avatar="https://avatar.url/john.jpg")

        report = AIReport.objects.create(
            user=self.regular_user,
            user_type='user',
            message="User posted inappropriate content in group #5.",
            reported_item_type='post',
            reported_item_id='5'
        )

        self.client.force_authenticate(user=self.admin_user)
        list_url = reverse('ai-reports-list')

        # GET paginated
        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        item = response.data['results'][0]
        self.assertEqual(item['profile_name'], "John Doe")
        self.assertEqual(item['avatar'], "https://avatar.url/john.jpg")
        self.assertEqual(item['user_type'], "user")
        self.assertEqual(item['message'], "User posted inappropriate content in group #5.")
        self.assertIn('created_at', item)

        # GET with filter
        response = self.client.get(f"{list_url}?user_type=coach")
        self.assertEqual(response.data['count'], 0)

        response = self.client.get(f"{list_url}?user_type=user")
        self.assertEqual(response.data['count'], 1)

        # POST create
        post_payload = {
            'user': str(self.regular_user.id),
            'user_type': 'user',
            'message': 'Flagged spam attempt in chat.',
            'reported_item_type': 'chat'
        }
        response = self.client.post(list_url, data=post_payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        new_report_id = response.data['id']

        # POST resolve endpoint
        resolve_url = reverse('ai-report-resolve', kwargs={'pk': new_report_id})
        resolve_payload = {
            'resolution_note': 'User warned and chat deleted.'
        }
        response = self.client.post(resolve_url, data=resolve_payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_resolved'])
        self.assertEqual(response.data['resolution_note'], 'User warned and chat deleted.')
        self.assertIsNotNone(response.data['resolved_at'])

        # POST warn endpoint with source=ai_reports
        from unittest.mock import patch
        warn_url = reverse('ai-report-warn', kwargs={'pk': new_report_id})
        warn_payload = {
            'message': 'Warning: Please adhere to community rules.'
        }
        with patch('django.core.mail.send_mail') as mock_send_mail:
            mock_send_mail.return_value = 1
            response = self.client.post(f"{warn_url}?source=ai_reports", data=warn_payload, format='json')
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertIn('Warning email sent successfully', response.data['message'])
            self.assertEqual(response.data['recipient'], self.regular_user.email)
            mock_send_mail.assert_called_once()

        report.refresh_from_db()
        self.assertTrue(report.is_warned)

        # DELETE detail
        detail_url = reverse('ai-report-detail', kwargs={'pk': new_report_id})
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(AIReport.objects.count(), 1)




