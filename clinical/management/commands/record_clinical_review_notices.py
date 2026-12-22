"""Record in-app re-review notices; run daily by an operator, no scheduler is installed."""
from django.core.management.base import BaseCommand

from clinical.notices import record_review_notices


class Command(BaseCommand):
    help = 'Append due-soon, overdue and expired notices for active clinical publications. Sends nothing.'

    def handle(self, *args, **options):
        counts = record_review_notices()
        self.stdout.write(' '.join(f'{key}={value}' for key, value in counts.items()))
