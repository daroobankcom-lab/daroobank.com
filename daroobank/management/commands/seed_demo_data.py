"""Fill the local demo database with fabricated records; see docs/LOCAL_REVIEW.md."""
from django.core.management.base import BaseCommand, CommandError

from daroobank.demo_data import PRODUCTS, DemoRefused, seed


class Command(BaseCommand):
    help = 'Add fabricated products to an empty local demo database. Needs DAROOBANK_DEMO_DATA=1.'

    def handle(self, *args, **options):
        try:
            created = seed()
        except DemoRefused as refusal:
            raise CommandError(str(refusal)) from None
        if created:
            self.stdout.write(f'Added {PRODUCTS} fabricated products.')
        else:
            self.stdout.write('The demo records are already there; nothing was changed.')
