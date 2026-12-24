"""Test runner guard for the optional disposable PostgreSQL exercises."""
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test.runner import DiscoverRunner


class IsolatedTestRunner(DiscoverRunner):
    """Reject parsed reuse/parallel options, including argparse abbreviations.

    Settings for one named exercise set `EVERY_TEST_MUST_RUN`: there, a skipped test or a
    label that holds no test is a failure, because either one would report success unproven.
    """

    def __init__(self, *args, keepdb=False, parallel=0, **kwargs):
        if keepdb or parallel:
            raise ImproperlyConfigured('Isolated exercises require a fresh, non-parallel database.')
        super().__init__(*args, keepdb=keepdb, parallel=parallel, **kwargs)
        self.every_test_must_run = getattr(settings, 'EVERY_TEST_MUST_RUN', False)

    def load_tests_for_label(self, label, discover_kwargs):
        tests = super().load_tests_for_label(label, discover_kwargs)
        if self.every_test_must_run and not (tests and tests.countTestCases()):
            raise ImproperlyConfigured(f'No test was found for {label}.')
        return tests

    def suite_result(self, suite, result, **kwargs):
        failures = super().suite_result(suite, result, **kwargs)
        if self.every_test_must_run and result.skipped:
            self.log(f'{len(result.skipped)} test(s) were skipped; every test must run here.')
            failures += len(result.skipped)
        return failures
