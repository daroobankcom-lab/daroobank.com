import re

from django import forms
from daroobank.forms import ExplicitBooleanField, RawControlsMixin, RawMultilineControlsMixin, SourceUploadRawControlsMixin
from daroobank.validation import valid_meaningful_reason
from .importer import MAX_FILE_BYTES
from .models import PriceCandidateReview
from .reviews import MAX_PK


class PriceUploadForm(SourceUploadRawControlsMixin, forms.Form):
    source_name = forms.CharField(label='نام منبع', max_length=200)
    source_url = forms.URLField(label='نشانی HTTPS منبع', max_length=200)
    csv_file = forms.FileField(label='فایل CSV مجاز')
    action = forms.ChoiceField(
        label='نوع عملیات', choices=[('preview', 'فقط بررسی آزمایشی'), ('stage', 'ثبت برای بررسی')],
        initial='preview',
    )
    rights_attested = ExplicitBooleanField(
        label='تأیید می‌کنم مجوز جمع‌آوری و ذخیره داخلی این داده را دارم.', required=False,
    )

    def clean_csv_file(self):
        upload = self.cleaned_data['csv_file']
        if upload.size > MAX_FILE_BYTES:
            raise forms.ValidationError('حجم فایل نباید بیشتر از ۲ مگابایت باشد.')
        return upload

    def clean(self):
        values = super().clean()
        if values.get('action') == 'stage' and not values.get('rights_attested'):
            self.add_error('rights_attested', 'برای ثبت داده باید مجوز را تأیید کنید.')
        return values


class PriceReviewForm(RawControlsMixin, RawMultilineControlsMixin, forms.Form):
    raw_control_fields = ('decision', 'expected_review', 'expected_product', 'expected_product_hash')
    raw_multiline_control_fields = ('reason',)
    decision = forms.ChoiceField(label='نتیجه بررسی اولیه', choices=[
        ('', 'یک نتیجه انتخاب کنید'),
        (PriceCandidateReview.ACCEPT_SUGGESTION, 'پذیرش اولیه پیشنهاد تطبیق'),
        (PriceCandidateReview.REJECT, 'رد نامزد'),
        (PriceCandidateReview.DEFER, 'نیاز به بررسی بیشتر'),
    ])
    reason = forms.CharField(label='توضیح و دلیل', min_length=12, max_length=1000, widget=forms.Textarea(attrs={'rows': 4}))
    expected_review = forms.IntegerField(min_value=0, max_value=MAX_PK, widget=forms.HiddenInput)
    expected_product = forms.IntegerField(min_value=0, max_value=MAX_PK, widget=forms.HiddenInput)
    expected_product_hash = forms.CharField(required=False, max_length=64, widget=forms.HiddenInput)

    def clean_expected_product_hash(self):
        value = self.cleaned_data['expected_product_hash']
        if value and not re.fullmatch(r'[0-9a-f]{64}', value):
            raise forms.ValidationError('شناسه تطبیق معتبر نیست.')
        return value


class PricePromoteForm(RawControlsMixin, forms.Form):
    """Explicit confirmation that a candidate should become a draft."""

    raw_control_fields = ('intent',)
    intent = forms.CharField(widget=forms.HiddenInput)

    def clean_intent(self):
        if self.cleaned_data['intent'] != 'promote':
            raise forms.ValidationError('Promotion was not explicitly confirmed.')
        return self.cleaned_data['intent']


class PriceObservationActionForm(RawControlsMixin, RawMultilineControlsMixin, forms.Form):
    """One decision on an observation: submit, approve, reject, publish or withdraw."""

    raw_control_fields = ('action', 'expected_status', 'expected_decision')
    raw_multiline_control_fields = ('reason',)
    action = forms.ChoiceField(label='اقدام', choices=[
        ('', 'یک اقدام انتخاب کنید'),
        ('submit', 'ارسال برای بررسی'),
        ('approve', 'تأیید مشاهده'),
        ('reject', 'رد و بازگشت به پیش‌نویس'),
        ('publish', 'انتشار مشاهده'),
        ('withdraw', 'لغو انتشار مشاهده'),
    ])
    reason = forms.CharField(label='توضیح و دلیل', required=False,
                             min_length=0, max_length=1000,
                             widget=forms.Textarea(attrs={'rows': 4}))
    expected_status = forms.ChoiceField(
        label='وضعیت مورد انتظار', widget=forms.HiddenInput,
        choices=[('draft', 'Draft'), ('submitted', 'Submitted'), ('approved', 'Approved'),
                             ('published', 'Published'), ('withdrawn', 'Withdrawn')],
    )
    # The latest decision on the page the actor saw; 0 when there was none.
    expected_decision = forms.IntegerField(min_value=0, max_value=MAX_PK, widget=forms.HiddenInput)

    def clean(self):
        values = super().clean()
        if values.get('action') == 'reject' and not (isinstance(values.get('reason'), str)
                                                     and 12 <= len(values['reason'].strip()) <= 1000):
            self.add_error('reason', 'دلیل رد باید بین ۱۲ تا ۱۰۰۰ نویسه باشد.')
        return values


class PriceReReviewForm(RawControlsMixin, RawMultilineControlsMixin, forms.Form):
    """A separate, explicit request for an independent fresh review cycle."""

    raw_control_fields = ('intent', 'expected_status', 'expected_decision')
    raw_multiline_control_fields = ('reason',)
    intent = forms.CharField(widget=forms.HiddenInput)
    expected_status = forms.ChoiceField(
        label='وضعیت مورد انتظار', widget=forms.HiddenInput,
        choices=[('approved', 'Approved')],
    )
    expected_decision = forms.IntegerField(min_value=0, max_value=MAX_PK, widget=forms.HiddenInput)
    reason = forms.CharField(label='دلیل بازبینی تازه', max_length=1000,
                             widget=forms.Textarea(attrs={'rows': 4}))

    def __init__(self, *args, auto_id='id_rereview_%s', **kwargs):
        super().__init__(*args, auto_id=auto_id, **kwargs)

    def clean_intent(self):
        if self.cleaned_data['intent'] != 're_review':
            raise forms.ValidationError('درخواست بازبینی تازه تأیید نشده است.')
        return self.cleaned_data['intent']

    def clean_reason(self):
        reason = self.cleaned_data['reason']
        if not valid_meaningful_reason(reason):
            raise forms.ValidationError('دلیل بازبینی تازه باید متن معنادار و غیرخالی باشد.')
        return reason.strip()
