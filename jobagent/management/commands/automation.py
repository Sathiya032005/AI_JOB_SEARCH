"""Run the scheduled searches, company checks, reminders and reports. Used by the automation service in docker-compose."""
import threading

from django.core.management.base import BaseCommand

from ...background import automation


class Command(BaseCommand):
    help = "Run scheduled work for users who turned automation on. It never applies to a job."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="do one pass and stop")
        parser.add_argument("--interval", type=int, default=automation.TICK_SECONDS, help="seconds between passes")

    def handle(self, *args, once, interval, **options):
        if once:
            self.stdout.write(f"Done: {automation.tick()}")
            return
        try:
            automation.run_forever(threading.Event(), max(30, interval))
        except KeyboardInterrupt:
            pass
