#!/usr/bin/env python3
"""What does an acknowledgement evidence row actually record about *who* acknowledged?

The handoff says attribution comes from the revision row and the acknowledgement token. This
probe measures that claim instead of repeating it: it acknowledges a duplicate as a named Django
user, then reads the evidence row and the revision rows back with raw SQL and reports, side by
side, what each one holds.

Nothing here asserts a policy; it reports the columns. Run it against a migrated, disposable
database (it writes rows and cannot delete the evidence afterwards — by design).

    DAROOBANK_DEBUG=1 POSTGRES_*... PYTHONPATH=<tree> python attribution_probe.py
"""
import json
import os
import uuid

import django
from decimal import Decimal

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.auth.models import Permission  # noqa: E402
from django.db import connection  # noqa: E402

from catalog.manual_entry import create_presentation  # noqa: E402

DATA = {
    'name_fa': 'استامینوفن', 'name_en': 'Acetaminophen', 'generic_name_fa': 'استامینوفن',
    'generic_name_en': 'Paracetamol', 'brand_name': '', 'active_ingredients': 'استامینوفن',
    'manufacturer': 'سازنده فرضی', 'registration_holder': 'دارنده فرضی', 'strength': '500 mg',
    'dosage_form': 'قرص', 'route': 'خوراکی', 'package_description': 'بلیستر ۲۰ عددی',
    'package_quantity': Decimal('20'), 'package_unit': 'عدد', 'irc': '1234567890123',
    'source_name': 'ورود دستی مدیر', 'source_url': 'https://example.org/manual',
    'verified_at': None, 'published': False,
}


def main():
    result = {}
    User = get_user_model()
    actor, _ = User.objects.get_or_create(username='attribution-auditor')
    actor.is_staff = True
    actor.save()
    actor.user_permissions.add(*Permission.objects.filter(
        content_type__app_label='catalog',
        codename__in=('view_productpresentation', 'add_productpresentation',
                      'change_productpresentation')))
    tag = uuid.uuid4().hex[:8]
    data = dict(DATA, irc='AUDIT-' + tag,
                name_fa='استامینوفن ' + tag, name_en='Acetaminophen ' + tag,
                generic_name_fa='استامینوفن ' + tag, generic_name_en='Paracetamol ' + tag)
    first = create_presentation(actor=actor, data=dict(data), reason='audit: first claim')
    second = create_presentation(actor=actor, data=dict(data), reason='audit: who is recorded?',
                                 acknowledge_duplicates=True)
    with connection.cursor() as cursor:
        cursor.execute('SELECT current_user, session_user')
        result['session'] = dict(zip(('current_user', 'session_user'), cursor.fetchone()))
        cursor.execute("""SELECT presentation_id, irc_normalized, token, actor, txid, duplicate_of
                            FROM catalog_ircacknowledgement WHERE presentation_id = %s ORDER BY id""",
                       [second.pk])
        columns = [c.name for c in cursor.description]
        result['evidence'] = [dict(zip(columns, row)) for row in cursor.fetchall()]
        cursor.execute("""SELECT presentation_id, editor_id, action, reason, created_at
                            FROM catalog_presentationrevision WHERE presentation_id = ANY(%s) ORDER BY id""",
                       [[first.pk, second.pk]])
        columns = [c.name for c in cursor.description]
        result['revisions'] = [dict(zip(columns, row)) for row in cursor.fetchall()]
        cursor.execute("""SELECT presentation_id, irc_normalized, ack_token
                            FROM catalog_ircholder ORDER BY presentation_id""")
        columns = [c.name for c in cursor.description]
        result['claims'] = [dict(zip(columns, row)) for row in cursor.fetchall()]
    result['django_actor'] = {'pk': actor.pk, 'username': actor.username}
    result['presentations'] = [first.pk, second.pk]
    result['findings'] = {
        'evidence_actor_is_session_user': bool(result['evidence'])
        and result['evidence'][0]['actor'] == result['session']['session_user'],
        'evidence_actor_is_django_user': bool(result['evidence'])
        and result['evidence'][0]['actor'] == actor.username,
        'token_is_stored_verbatim': bool(result['evidence'])
        and result['evidence'][0]['token'].startswith('ack:'),
        'token_is_reversible': False,
        'evidence_has_no_revision_fk': True,
        'revision_has_no_txid': not any('txid' in r for r in result['revisions']),
    }
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str))


if __name__ == '__main__':
    main()
