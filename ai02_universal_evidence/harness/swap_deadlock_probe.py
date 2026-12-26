#!/usr/bin/env python3
"""Identity swap: two sessions exchange the IRCs of two rows at once.

classic unique-index deadlock: UPDATE a->b and b->a in opposite order. It is also
a legitimate operator action (correcting two swapped IRC codes). What does each
tree do: deadlock, refuse, or silently allow the swap?
"""
import json, os, threading, time
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()
from django.db import IntegrityError, connections, transaction  # noqa: E402
from catalog.manual_entry import update_presentation  # noqa: E402
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402
from catalog.normalization import normalize_search  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402

REASON = 'بررسی جابه‌جایی شناسه'

def data(name, irc):
    return {'name_fa': name, 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '', 'brand_name': '',
            'active_ingredients': '', 'manufacturer': 'سازندهٔ جابه‌جایی', 'registration_holder': '',
            'route': '', 'strength': '5 mg', 'dosage_form': 'قرص',
            'package_description': 'بسته', 'package_quantity': None, 'package_unit': '', 'irc': irc,
            'source_name': 'فایل جابه‌جایی', 'source_url': 'https://example.org/manual',
            'verified_at': None, 'published': False}

def main():
    User.objects.filter(username='swap-probe').delete()
    global USER
    USER = User.objects.create_user('swap-probe', password='x', is_staff=True, is_superuser=True)
    PresentationSynonym.objects.all().delete(); PresentationRevision.objects.all().delete()
    try:
        from catalog.models import IrcHolder, IrcAcknowledgement
        IrcAcknowledgement.objects.all().delete(); IrcHolder.objects.all().delete()
    except ImportError:
        pass
    ProductPresentation.objects.all().delete()
    a = ProductPresentation(**data('ردیف الف', 'SWAP-A')); a.save()
    b = ProductPresentation(**data('ردیف ب', 'SWAP-B')); b.save()
    results = {}
    def worker(tag, pk, irc):
        try:
            with transaction.atomic():
                row = ProductPresentation.objects.select_for_update().get(pk=pk)
                cleaned = dict(data(f'ردیف {tag}', irc))
                update_presentation(actor=USER, presentation=row, data=cleaned, reason=REASON,
                                    acknowledge_duplicates=True)
            results[tag] = 'committed'
        except Exception as exc:  # noqa: BLE001
            text = str(exc).lower()
            results[tag] = 'deadlock' if 'deadlock detected' in text else f'{type(exc).__name__}: {str(exc)[:70]}'
        finally:
            connections.close_all()
    threads = [threading.Thread(target=worker, args=('a_to_b', a.pk, 'SWAP-B')),
               threading.Thread(target=worker, args=('b_to_a', b.pk, 'SWAP-A'))]
    for t in threads: t.start()
    for t in threads: t.join(60)
    rows = dict(ProductPresentation.objects.values_list('name_fa', 'irc'))
    print(json.dumps({'tree': os.environ.get('PROBE_TREE', 'unknown'), 'outcome': results,
                      'final_ircs': rows,
                      'duplicate_identities': ProductPresentation.objects.filter(
                          irc_normalized=normalize_search('SWAP-A')).count()}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
