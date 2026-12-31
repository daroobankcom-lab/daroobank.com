import os, sys, io
os.environ.setdefault('DJANGO_SETTINGS_MODULE','daroobank.synthetic_test_settings')
os.environ['POSTGRES_DB']='daroobank_uiacc2'
sys.path.insert(0,'/tmp/ui-acc2-d')
import django; django.setup()
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.utils import timezone
U=get_user_model()
def user(name, app, perms):
    u,_=U.objects.get_or_create(username=name, defaults={'is_staff':True})
    u.is_staff=True; u.set_password('ui-review-password'); u.save()
    u.user_permissions.add(*Permission.objects.filter(content_type__app_label=app, codename__in=perms))
    return u
owner=user('ui-owner','catalog',['view_productpresentation','add_productpresentation','change_productpresentation'])
user('ui-viewer','catalog',['view_productpresentation'])
adder=user('ui-adder','catalog',['view_productpresentation','add_productpresentation'])
reviewer=user('ui-reviewer','catalog',['view_productpresentation','change_productpresentation'])
stager=user('ui-price-stager','pricing',['view_pricecandidate','add_pricecandidate'])
pauthor=user('ui-price-author','pricing',['view_pricecandidate','review_pricecandidate'])
previewer=user('ui-price-reviewer','pricing',['view_pricecandidate','review_pricecandidate'])

from catalog.manual_entry import create_presentation
from catalog.test_manual_entry import DATA, REASON
def prod(name, irc, published=False, verified=False, **over):
    from catalog.models import ProductPresentation
    ex=ProductPresentation.objects.filter(irc=irc).first()
    if ex: return ex
    d={**DATA,'name_fa':name,'irc':irc,'manufacturer':'سازنده فرضی پذیرش','verified_at':timezone.now() if verified else None,'published':published}
    d.update(over)
    return create_presentation(actor=owner, data=d, reason=REASON)
priced=prod('داروی قیمت‌دار ساختگی پذیرش','UIACC-PRICED-001',published=True,verified=True)
pub=prod('داروی منتشر ساختگی پذیرش','UIACC-PUB-002',published=True,verified=True)
draft=prod('داروی پیش‌نویس ساختگی پذیرش','UIACC-DRAFT-001')
longp=prod('داروی ساختگی با نام بسیار طولانی برای آزمون برش متن و سرریز در فهرست نتایج و صفحه جزئیات محصول در عرض‌های مختلف نمایش','UIACC-LONG-001',published=True,verified=True)
print('products:', priced.pk, pub.pk, draft.pk, longp.pk)

from pricing.importer import stage_csv
from ingestion.receipts import stage_price_with_receipt
from pricing.test_workflow import csv_bytes
from pricing.approvals import approve, create_draft, publish, submit_for_review
from pricing.models import PriceCandidate
def stage_price(sid, amount, eff):
    row=dict(source_record_id=sid, irc='UIACC-PRICED-001', manufacturer='سازنده فرضی پذیرش',
             strength='500 mg', dosage_form='قرص', package_description='بسته ۲۰ عددی', amount=amount,
             currency='RIAL', category='retail', unit='package', effective_date=eff, source_published_date='2026-01-01')
    # match DATA identity used by prod(): strength etc from DATA
    row.update(strength=DATA['strength'], dosage_form=DATA['dosage_form'], package_description=DATA['package_description'], manufacturer='سازنده فرضی پذیرش')
    stage_price_with_receipt(io.BytesIO(csv_bytes([row])), 'منبع ساختگی پذیرش UI', 'https://example.org/ui-prices',
                             actor=stager, rights_attested=True)
    return PriceCandidate.objects.get(source_record_id=sid)
c1=stage_price('ui-price-1','1234567','2026-01-01')
c2=stage_price('ui-price-2','1750000','2026-06-01')
print('candidates:', c1, c2)
for cand in (c1,c2):
    draftp=create_draft(candidate=cand, author=pauthor)
    submit_for_review(draftp, actor=pauthor)
    approve(draftp, reviewer=previewer)
    publish(draftp, actor=previewer, reason='انتشار قیمت ساختگی پذیرش UI.')
    print('published price draft for', cand.source_record_id)
# unpublished staged price (must NOT show publicly)
c3=stage_price('ui-price-3','9999999','2026-09-01')
print('unpublished staged:', c3)
print('SEED_DONE priced_pk=',priced.pk,'pub_pk=',pub.pk,'draft_pk=',draft.pk,'long_pk=',longp.pk)
