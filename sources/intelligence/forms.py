from django import forms

from catalog.normalization import normalize_search
from daroobank.forms import ExplicitBooleanField, RawControlsMixin, RawMultilineControlsMixin

from . import labels
from .models import MonitoredSource
from .parsing import MAX_ROWS
from .registry import (CANONICAL_FIELDS, CODE, MAX_PK, STATUSES, RegistryError, config_of, validate_config)


def _choices(table):
    return [('', 'یک گزینه انتخاب کنید'), *table.items()]


def _reason():
    return forms.CharField(label='دلیل', min_length=12, max_length=1000, widget=forms.Textarea(attrs={'rows': 4}))


def _date(label):
    return forms.DateField(label=label, input_formats=['%Y-%m-%d'], widget=forms.DateInput(attrs={'type': 'date'}))


class IntelligenceForm(RawControlsMixin, RawMultilineControlsMixin, forms.Form):
    raw_multiline_control_fields = ('reason',)


class SourceConfigForm(IntelligenceForm):
    """The whole registration; canonical fields and statuses are the only mapping targets."""
    raw_multiline_control_fields = ('restrictions', 'reason', *(f'status_{status}' for status in STATUSES))
    name = forms.CharField(label='نام منبع', max_length=200)
    authority = forms.CharField(label='مرجع رسمی مسئول', max_length=200)
    official_url = forms.URLField(label='نشانی رسمی HTTPS', max_length=200)
    access_method = forms.ChoiceField(label='روش دسترسی', choices=_choices(labels.METHODS))
    endpoint_url = forms.URLField(label='نشانی API مجاز (فقط برای روش API)', max_length=200, required=False)
    coverage = forms.ChoiceField(label='پوشش هر نوبت', choices=_choices(labels.COVERAGE))
    interval_hours = forms.IntegerField(label='فاصله بررسی (ساعت)', min_value=1, max_value=8784, initial=168)
    restrictions = forms.CharField(label='محدودیت‌های دسترسی (بدون اطلاعات محرمانه)', max_length=1000, required=False,
                                   widget=forms.Textarea(attrs={'rows': 3}))
    enabled = ExplicitBooleanField(label='منبع فعال است', required=False, initial=True)

    def __init__(self, *args, source=None, **kwargs):
        if source is not None:
            current = config_of(source)
            statuses = {status: '\n'.join(key for key, value in source.status_map.items() if value == status)
                        for status in STATUSES}
            kwargs['initial'] = {**current, 'expected_version': source.config_version,
                                 **{f'column_{name}': column for name, column in source.field_map.items()},
                                 **{f'status_{status}': text for status, text in statuses.items()}}
        super().__init__(*args, **kwargs)
        for name in CANONICAL_FIELDS:
            self.fields[f'column_{name}'] = forms.CharField(
                label=f'ستون منبع برای «{labels.FIELDS[name]}»', max_length=100, required=False)
        for status in STATUSES:
            self.fields[f'status_{status}'] = forms.CharField(
                label=f'عبارت‌های منبع برای «{labels.STATUS_VALUES[status]}» (هر خط یک عبارت)', max_length=1000,
                required=False, widget=forms.Textarea(attrs={'rows': 2}))
        if source is None:
            self.fields['code'] = forms.CharField(label='کد داخلی منبع (لاتین کوچک، رقم و خط تیره)', max_length=40)
        else:
            self.fields['expected_version'] = forms.IntegerField(min_value=1, max_value=2_147_483_647,
                                                                 widget=forms.HiddenInput)
        self.fields['reason'] = _reason()
        self.raw_control_fields = tuple(name for name in self.fields if name not in self.raw_multiline_control_fields)
        self.order_fields(['code'])

    def clean_code(self):
        if not CODE.fullmatch(self.cleaned_data['code']):
            raise forms.ValidationError('کد منبع معتبر نیست.')
        return self.cleaned_data['code']

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        status_map = {}
        for status in STATUSES:
            for line in data[f'status_{status}'].splitlines():
                key = normalize_search(line)
                if key and status_map.setdefault(key, status) != status:
                    raise forms.ValidationError('یک عبارت وضعیت برای دو معنی متفاوت ثبت شده است.')
        config = {name: data[name] for name in ('name', 'authority', 'official_url', 'access_method', 'endpoint_url',
                                                'coverage', 'interval_hours', 'enabled')}
        config['restrictions'] = data['restrictions'].replace('\r\n', '\n')
        config['field_map'] = {name: data[f'column_{name}'] for name in CANONICAL_FIELDS if data[f'column_{name}']}
        config['status_map'] = status_map
        try:
            validate_config(config)
        except RegistryError as exc:
            raise forms.ValidationError(str(exc)) from exc
        data['config'] = config
        return data


class AuthorizationForm(IntelligenceForm):
    raw_control_fields = ('decision', 'claim_id', 'starts_on', 'expires_on', 'min_interval_minutes',
                          'expected_authorization', 'expected_version', 'attestation')
    decision = forms.ChoiceField(label='تصمیم', choices=_choices(labels.AUTHORIZATIONS))
    claim_id = forms.IntegerField(label='شناسه ادعای حقوق منبع', min_value=1, max_value=MAX_PK)
    starts_on = _date('شروع مجوز (میلادی YYYY-MM-DD)')
    expires_on = _date('پایان مجوز (میلادی YYYY-MM-DD)')
    min_interval_minutes = forms.IntegerField(label='حداقل فاصله مجاز بین درخواست‌ها (دقیقه)', min_value=60,
                                              max_value=527_040, initial=1440)
    reason = _reason()
    attestation = ExplicitBooleanField(label='مدرک اجازه جمع‌آوری و نگهداری را دیده‌ام و مسئولیت این تصمیم را می‌پذیرم.')
    expected_authorization = forms.IntegerField(min_value=0, max_value=MAX_PK, widget=forms.HiddenInput)
    expected_version = forms.IntegerField(min_value=1, max_value=2_147_483_647, widget=forms.HiddenInput)


class CheckUploadForm(IntelligenceForm):
    raw_control_fields = ('expected_total', 'rights_attested')
    raw_multiline_control_fields = ()
    file = forms.FileField(label='فایل دریافت‌شده از مسیر مجاز')
    expected_total = forms.IntegerField(label='تعداد کل ورودی‌ها که منبع اعلام کرده است (اختیاری)', min_value=1,
                                        max_value=MAX_ROWS, required=False)
    rights_attested = ExplicitBooleanField(label='این فایل از همان مسیر مجاز ثبت‌شده دریافت شده است.')

    def clean(self):
        data = super().clean()
        if hasattr(self.files, 'getlist') and len(self.files.getlist(self.add_prefix('file'))) > 1:
            self.add_error('file', 'بیش از یک فایل ارسال شده است.')
        return data


class HoldDecisionForm(IntelligenceForm):
    raw_control_fields = ('decision',)
    decision = forms.ChoiceField(label='تصمیم', choices=[
        ('', 'یک گزینه انتخاب کنید'), ('release', 'مقایسه شود و یافته‌ها ثبت شوند'), ('discard', 'کنار گذاشته شود')])
    reason = _reason()


class FindingReviewForm(IntelligenceForm):
    raw_control_fields = ('decision', 'expected_review', 'expected_hash')
    decision = forms.ChoiceField(label='نتیجه بازبینی', choices=_choices(labels.REVIEWS))
    reason = _reason()
    expected_review = forms.IntegerField(min_value=0, max_value=MAX_PK, widget=forms.HiddenInput)
    expected_hash = forms.RegexField(r'\A[0-9a-f]{64}\Z', widget=forms.HiddenInput)


class FindingFilterForm(forms.Form):
    state = forms.ChoiceField(label='وضعیت', required=False, choices=[('', 'باز'), ('closed', 'بسته‌شده'), ('all', 'همه')])
    kind = forms.ChoiceField(label='نوع', required=False, choices=[('', 'همه'), *labels.KINDS.items()])
    severity = forms.ChoiceField(label='اهمیت', required=False, choices=[('', 'همه'), *labels.LEVELS.items()])
    source = forms.ModelChoiceField(label='منبع', required=False, empty_label='همه',
                                    queryset=MonitoredSource.objects.none(), to_field_name='code')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['source'].queryset = MonitoredSource.objects.order_by('code')
        self.fields['source'].label_from_instance = lambda source: source.name
