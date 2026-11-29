import datetime
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.exceptions import NotFound, ValidationError
from apps.ai.models import (
    AIPersonalitySetting,
    AIQuickSetting,
    DailyWisdomQuote,
    MilestoneDay,
    AITriggerLog,
    AIRule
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
    delete_daily_wisdom_quote,
    get_daily_wisdom_for_date
)
from apps.ai.services.milestones import (
    list_milestone_days,
    create_or_update_milestone_day,
    delete_milestone_day,
    get_milestone_by_day
)
from apps.ai.services.logging import log_ai_trigger
from apps.ai.services.stats import (
    get_ai_stats_overview,
    get_ai_control_panel_overview_data
)

User = get_user_model()


class AIServicesTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='testadmin@example.com', password='password123', role='admin')

    def test_personality_settings_singleton_and_update(self):
        setting = get_ai_personality_setting()
        self.assertEqual(setting.tone, 'Empathetic')
        self.assertEqual(setting.empathy_level, 80)

        updated = update_ai_personality_setting({
            'tone': 'Humorous',
            'empathy_level': 65,
            'custom_instructions': 'Be cheerful.'
        })
        self.assertEqual(updated.tone, 'Humorous')
        self.assertEqual(updated.empathy_level, 65)
        self.assertEqual(updated.custom_instructions, 'Be cheerful.')

    def test_quick_settings_singleton_and_update(self):
        setting = get_ai_quick_setting()
        self.assertTrue(setting.daily_wisdom)
        self.assertEqual(setting.daily_wisdom_source, 'MANUAL')

        updated = update_ai_quick_setting({
            'daily_wisdom': False,
            'emotional_detection': False,
            'daily_wisdom_source': 'AI_MODE'
        })
        self.assertFalse(updated.daily_wisdom)
        self.assertFalse(updated.emotional_detection)
        self.assertEqual(updated.daily_wisdom_source, 'AI_MODE')

    def test_daily_wisdom_crud_services(self):
        date_today = datetime.date(2026, 6, 26)
        quote = create_or_update_daily_wisdom_quote(date_today, "Begin where you are.")
        self.assertEqual(quote.quote, "Begin where you are.")
        self.assertEqual(quote.date, date_today)

        # Upsert
        quote_updated = create_or_update_daily_wisdom_quote(date_today, "Updated quote.")
        self.assertEqual(quote_updated.id, quote.id)
        self.assertEqual(quote_updated.quote, "Updated quote.")

        # List
        quotes = list_daily_wisdom_quotes()
        self.assertEqual(quotes.count(), 1)

        # Get by date
        fetched = get_daily_wisdom_for_date(date_today)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.quote, "Updated quote.")

        # Delete
        delete_daily_wisdom_quote(str(quote.id))
        self.assertEqual(list_daily_wisdom_quotes().count(), 0)

        with self.assertRaises(NotFound):
            delete_daily_wisdom_quote(str(quote.id))

        with self.assertRaises(ValidationError):
            create_or_update_daily_wisdom_quote(date_today, "   ")

    def test_milestone_days_crud_services(self):
        milestone = create_or_update_milestone_day(3, "Stay strong.")
        self.assertEqual(milestone.day, 3)
        self.assertEqual(milestone.quote, "Stay strong.")

        # Upsert
        milestone_updated = create_or_update_milestone_day(3, "New quote.")
        self.assertEqual(milestone_updated.id, milestone.id)
        self.assertEqual(milestone_updated.quote, "New quote.")

        # List & Get
        milestones = list_milestone_days()
        self.assertEqual(milestones.count(), 1)
        self.assertEqual(get_milestone_by_day(3).quote, "New quote.")

        # Delete
        delete_milestone_day(str(milestone.id))
        self.assertEqual(list_milestone_days().count(), 0)

        with self.assertRaises(NotFound):
            delete_milestone_day(str(milestone.id))

        with self.assertRaises(ValidationError):
            create_or_update_milestone_day(-1, "Invalid day.")

    def test_logging_and_stats_calculation(self):
        # Create triggers
        log_ai_trigger('daily_wisdom', is_success=True, response_time_seconds=1.0, user=self.user)
        log_ai_trigger('daily_wisdom', is_success=True, response_time_seconds=1.4, user=self.user)
        log_ai_trigger('emotional_detection', is_success=False, response_time_seconds=1.2, user=self.user)

        AIRule.objects.create(name='Milestone Checker', rule_type='automation', is_active=True)
        MilestoneDay.objects.create(day=7, quote="One week complete!")

        stats = get_ai_stats_overview()
        self.assertEqual(stats['ai_triggers_today'], 3)
        self.assertEqual(stats['success_rate'], '67%')
        self.assertEqual(stats['average_response_time'], '1.2s')
        self.assertGreaterEqual(stats['active_rules'], 4)  # 1 AIRule + 3 quick settings + 1 milestone

        overview = get_ai_control_panel_overview_data()
        self.assertIn('stats', overview)
        self.assertIn('personality_settings', overview)
        self.assertIn('quick_settings', overview)

    def test_ai_reports_services(self):
        from apps.ai.services.reports import (
            list_ai_reports,
            create_ai_report,
            get_ai_report_by_id,
            update_ai_report_status,
            resolve_ai_report,
            send_ai_report_warning,
            delete_ai_report
        )
        from unittest.mock import patch

        report = create_ai_report(
            user=self.user,
            message="Profanity detected in post #102.",
            user_type='user',
            reported_item_type='post',
            reported_item_id='102'
        )
        self.assertEqual(report.user, self.user)
        self.assertEqual(report.user_type, 'user')
        self.assertEqual(report.message, "Profanity detected in post #102.")
        self.assertFalse(report.is_resolved)

        # List
        reports = list_ai_reports(user_type='user', is_resolved=False)
        self.assertEqual(reports.count(), 1)

        # Search
        reports_searched = list_ai_reports(search='Profanity')
        self.assertEqual(reports_searched.count(), 1)

        # Update status
        updated = update_ai_report_status(str(report.id), is_resolved=True)
        self.assertTrue(updated.is_resolved)

        # Resolve with note
        resolved = resolve_ai_report(str(report.id), resolution_note="Post deleted and user warned.")
        self.assertTrue(resolved.is_resolved)
        self.assertEqual(resolved.resolution_note, "Post deleted and user warned.")
        self.assertIsNotNone(resolved.resolved_at)

        # Send warning email
        with patch('django.core.mail.send_mail') as mock_send_mail:
            mock_send_mail.return_value = 1
            warn_result = send_ai_report_warning(
                report_id=str(report.id),
                warning_message="Please avoid profanity in posts.",
                subject="Community Guidelines Warning"
            )
            self.assertTrue(warn_result['sent'])
            self.assertEqual(warn_result['user_email'], self.user.email)
            mock_send_mail.assert_called_once()

        # Get by id
        fetched = get_ai_report_by_id(str(report.id))
        self.assertEqual(fetched.id, report.id)

        # Delete
        delete_ai_report(str(report.id))
        self.assertEqual(list_ai_reports().count(), 0)



