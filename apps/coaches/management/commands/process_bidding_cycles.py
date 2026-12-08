import logging
import signal
import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from apps.dashboard.services.bidding_management import ensure_bidding_cycle_up_to_date
from apps.coaches.services.bookings import send_upcoming_session_reminders

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = (
        "Finalizes expired active bidding sessions and starts the next cycle when "
        "automation is enabled. Uses an O(1) cache gate so idle checks cause virtually zero DB load."
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._stop_requested = False

    def add_arguments(self, parser):
        parser.add_argument(
            '--loop',
            action='store_true',
            help='Keep running continuously at the specified interval (for Docker/supervisor workers).',
        )
        parser.add_argument(
            '--interval',
            type=int,
            default=60,
            help='Polling interval in seconds when --loop is enabled (default: 60).',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Bypass the cache gate and force a database check.',
        )

    def _handle_signal(self, signum, frame):
        self._stop_requested = True

    def handle(self, *args, **options):
        run_loop = options['loop']
        interval = max(10, int(options['interval']))
        force_check = options['force']

        if not run_loop:
            changed = ensure_bidding_cycle_up_to_date(force_check=force_check)
            reminders = send_upcoming_session_reminders(minutes_before=15)
            msg = "Bidding cycle rolled over." if changed else "No expired bidding cycles."
            if reminders:
                msg += f" Sent {reminders} session reminder(s)."
            self.stdout.write(self.style.SUCCESS(msg))
            return

        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)

        self.stdout.write(
            self.style.SUCCESS(f"Starting bidding cycle scheduler (interval={interval}s)...")
        )

        while not self._stop_requested:
            try:
                close_old_connections()
                changed = ensure_bidding_cycle_up_to_date(force_check=force_check)
                if changed:
                    self.stdout.write(self.style.SUCCESS("Bidding cycle rolled over."))
                reminders = send_upcoming_session_reminders(minutes_before=15)
                if reminders:
                    self.stdout.write(self.style.SUCCESS(f"Sent {reminders} session reminder(s)."))
            except Exception as exc:
                logger.exception("Error while processing bidding cycles: %s", exc)
                self.stderr.write(self.style.ERROR(f"Error processing bidding cycles: {exc}"))
            finally:
                close_old_connections()

            # Sleep in 1-second increments so SIGTERM exits promptly
            for _ in range(interval):
                if self._stop_requested:
                    break
                time.sleep(1)

        self.stdout.write(self.style.SUCCESS("Bidding cycle scheduler stopped gracefully."))
