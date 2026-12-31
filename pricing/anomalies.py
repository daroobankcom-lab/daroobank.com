"""Exception detection for an observation about to be approved.

Detection never blocks approval by itself: an exception is recorded on the
observation (``anomaly_reasons`` plus ``anomaly_flagged``) and publication
then requires a recorded reason. A verified price is never silently
replaced because of an anomaly, and no exception rewrites the predecessor
observation that raised it.

The checks are deliberately about what changed *between* approved
observations of the same package, plus the one missing value approval can
see. Currency, category and unit changes are compared against the latest
approved/published observation of the same package regardless of those
fields, because a comparable predecessor (same package, category, unit and
currency) by definition cannot exist across such a change — without this
comparison a currency change would look like a first observation. The
percentage threshold stays the disabled-by-default
``PRICE_ANOMALY_THRESHOLD`` setting; no number is invented here.
"""
from decimal import Decimal

from .models import PriceObservation

MISSING_EFFECTIVE_DATE = 'missing_effective_date'
CURRENCY_CHANGE = 'currency_change'
CATEGORY_CHANGE = 'category_change'
UNIT_CHANGE = 'unit_change'
BACKDATED = 'backdated'
CHANGE_ABOVE_THRESHOLD = 'change_above_threshold'


def latest_approved_for_package(observation):
    """Latest approved/published observation of the same package, if any.

    Ordered by source publication date, then collection order, so the
    result is the most recently published approved observation rather than
    an arbitrary row. The observation itself is never its own predecessor.
    """
    return (PriceObservation.objects
            .filter(package_id=observation.package_id,
                    status__in=[PriceObservation.STATUS_APPROVED,
                                PriceObservation.STATUS_PUBLISHED])
            .exclude(pk=observation.pk)
            .order_by('-source_published_date', '-collected_at', '-pk')
            .first())


def detect_anomalies(observation, *, comparable_predecessor=None,
                    latest_package_predecessor=None, change_percent=None,
                    threshold=None):
    """Ordered, de-duplicated exception codes for one observation."""
    reasons = []
    if observation.source_effective_date is None:
        reasons.append(MISSING_EFFECTIVE_DATE)
    latest = latest_package_predecessor
    if latest is not None:
        if observation.declared_currency != latest.declared_currency:
            reasons.append(CURRENCY_CHANGE)
        if observation.price_category != latest.price_category:
            reasons.append(CATEGORY_CHANGE)
        if observation.unit != latest.unit:
            reasons.append(UNIT_CHANGE)
        if (observation.source_effective_date is not None
                and latest.source_effective_date is not None
                and observation.source_effective_date < latest.source_effective_date):
            reasons.append(BACKDATED)
    if (comparable_predecessor is not None and change_percent is not None
            and threshold is not None
            and abs(change_percent) > Decimal(str(threshold))):
        reasons.append(CHANGE_ABOVE_THRESHOLD)
    return reasons
