"""Run due checks of authorized API sources; read-only unless ``--apply`` is given."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from sources.intelligence.checks import CheckConflict
from sources.intelligence.health import due_api_sources
from sources.intelligence.models import SourceCheck
from sources.intelligence.runner import run_api_check


class Command(BaseCommand):
    help = 'List due official-source checks, or run them with --apply. Never changes the medicine catalog.'

    def add_arguments(self, parser):
        parser.add_argument('--source', default='', help='Limit the run to one source code.')
        parser.add_argument('--apply', action='store_true', help='Contact due sources and record the results.')

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Only synthetic development environments are supported.')
        due = [source for source in due_api_sources() if options['source'] in ('', source.code)]
        if not options['apply']:
            for source in due:
                self.stdout.write(f'due {source.code}')
            self.stdout.write(f'due_sources={len(due)} (read-only; use --apply to run)')
            return
        problems = 0
        for source in due:
            try:
                check = run_api_check(source_id=source.pk)
            except CheckConflict:
                self.stdout.write(f'{source.code} busy')
                continue
            except Exception as exc:  # One broken source must not stop the others.
                problems += 1
                self.stdout.write(f'{source.code} internal_error {type(exc).__name__}')
                continue
            problems += check.state not in (SourceCheck.APPLIED, SourceCheck.DUPLICATE)
            self.stdout.write(f'{source.code} {check.state} {check.failure_code}'.rstrip())
        if problems:
            raise CommandError(f'{problems} source checks need attention; see the staff findings page.')
