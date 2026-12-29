"""Forms for the owner-operated manual catalog entry workflow (AI-02)."""
from django import forms

from .intake import MAX_FILE_BYTES
from .models import PRESENTATION_EDITABLE_FIELDS

LABELS = {
    'name_fa': 'نام فارسی', 'name_en': 'نام انگلیسی', 'generic_name_fa': 'نام ژنریک فارسی',
    'generic_name_en': 'نام ژنریک انگلیسی', 'brand_name': 'نام تجاری', 'active_ingredients': 'مواد مؤثره',
    'manufacturer': 'تولیدکننده', 'registration_holder': 'دارنده پروانه', 'strength': 'قدرت/غلظت',
    'dosage_form': 'شکل دارویی', 'route': 'راه مصرف', 'package_description': 'شرح بسته',
    'package_quantity': 'مقدار بسته', 'package_unit': 'واحد بسته', 'irc': 'کد IRC',
    'source_name': 'نام منبع', 'source_url': 'نشانی HTTPS منبع', 'verified_at': 'تاریخ راستی‌آزمایی',
    'published': 'انتشار عمومی',
}
REQUIRED = {'name_fa', 'manufacturer', 'strength', 'dosage_form', 'package_description', 'source_name', 'source_url'}


class PresentationEntryForm(forms.Form):
    name_fa = forms.CharField(label=LABELS['name_fa'], max_length=200)
    name_en = forms.CharField(label=LABELS['name_en'], max_length=200, required=False)
    generic_name_fa = forms.CharField(label=LABELS['generic_name_fa'], max_length=200, required=False)
    generic_name_en = forms.CharField(label=LABELS['generic_name_en'], max_length=200, required=False)
    brand_name = forms.CharField(label=LABELS['brand_name'], max_length=200, required=False)
    active_ingredients = forms.CharField(label=LABELS['active_ingredients'], max_length=1000, required=False,
                                         widget=forms.Textarea(attrs={'rows': 2}))
    manufacturer = forms.CharField(label=LABELS['manufacturer'], max_length=200)
    registration_holder = forms.CharField(label=LABELS['registration_holder'], max_length=200, required=False)
    strength = forms.CharField(label=LABELS['strength'], max_length=100)
    dosage_form = forms.CharField(label=LABELS['dosage_form'], max_length=100)
    route = forms.CharField(label=LABELS['route'], max_length=100, required=False)
    package_description = forms.CharField(label=LABELS['package_description'], max_length=200)
    package_quantity = forms.DecimalField(label=LABELS['package_quantity'], max_digits=12, decimal_places=4,
                                          min_value=0, required=False)
    package_unit = forms.CharField(label=LABELS['package_unit'], max_length=50, required=False)
    irc = forms.CharField(label=LABELS['irc'], max_length=80, required=False)
    source_name = forms.CharField(label=LABELS['source_name'], max_length=200)
    source_url = forms.URLField(label=LABELS['source_url'], max_length=200)
    verified_at = forms.DateTimeField(label=LABELS['verified_at'], required=False,
                                      widget=forms.DateTimeInput(attrs={'type': 'datetime-local', 'step': 1},
                                                                 format='%Y-%m-%dT%H:%M:%S'))
    # A datetime-local field only accepts `YYYY-MM-DDTHH:MM[:SS]` values, so the
    # widget formats the initial date with a T separator; Django's default
    # space-separated rendering would be discarded by the browser, blanking an
    # existing verification date on every edit of the record.
    published = forms.BooleanField(label=LABELS['published'], required=False)
    synonyms = forms.CharField(label='مترادف‌ها و گونه‌های املایی (هر خط یک مورد)', max_length=4000, required=False,
                               widget=forms.Textarea(attrs={'rows': 3}))
    reason = forms.CharField(label='دلیل ثبت/ویرایش', max_length=1000, widget=forms.Textarea(attrs={'rows': 2}))
    acknowledge_duplicates = forms.BooleanField(
        label='از رکوردهای مشابه دقیق آگاهم و با مسئولیت خودم ادامه می‌دهم.', required=False)

    def entry_data(self):
        data = self.cleaned_data
        return {field: (data[field] if field != 'package_quantity' or data[field] is not None else None)
                for field in PRESENTATION_EDITABLE_FIELDS}

    def synonym_list(self):
        return [line.strip() for line in self.cleaned_data.get('synonyms', '').splitlines() if line.strip()]


class ManualCsvImportForm(forms.Form):
    source_name = forms.CharField(label='نام منبع', max_length=200)
    source_url = forms.URLField(label='نشانی HTTPS منبع', max_length=200)
    csv_file = forms.FileField(label='فایل CSV (همان قالب ورود فرآورده)')
    reason = forms.CharField(label='دلیل ورود گروهی', max_length=1000, widget=forms.Textarea(attrs={'rows': 2}))

    def clean_csv_file(self):
        file = self.cleaned_data['csv_file']
        if file.size > MAX_FILE_BYTES:
            raise forms.ValidationError('حجم فایل نباید بیشتر از یک مگابایت باشد.')
        return file


# Persian validation messages: Django's built-in field defaults are English.
# They are attached after the class bodies so the pinned writers site on the
# verified_at field declaration keeps its exact line number; Field.validate
# reads `required` from `field.error_messages` at validation time and
# Field.run_validators rewrites a raised validator code through the same
# mapping, so mutating the base-field instances here is complete.
_PERSIAN_ERRORS = {
    'required': 'این فیلد الزامی است.',
    'max_length': 'مقدار این فیلد نباید بیش از %(limit_value)s نویسه باشد.',
    'invalid': 'مقدار واردشده معتبر نیست.',
    'min_value': 'مقدار نباید کمتر از %(min_value)s باشد.',
    'max_value': 'مقدار نباید بیشتر از %(max_value)s باشد.',
    'max_digits': 'مجموع رقم‌های عدد بیش از حد مجاز است.',
    'max_decimal_places': 'تعداد اعشار بیش از حد مجاز است.',
}
_PERSIAN_URL_ERRORS = {**_PERSIAN_ERRORS,
                       'invalid': 'نشانی واردشده معتبر نیست؛ نشانی باید HTTPS معتبر باشد.'}
for _field in PresentationEntryForm.base_fields.values():
    _field.error_messages = {**_field.error_messages, **_PERSIAN_ERRORS}
PresentationEntryForm.base_fields['source_url'].error_messages.update(_PERSIAN_URL_ERRORS)
PresentationEntryForm.base_fields['verified_at'].error_messages['invalid'] = 'تاریخ/زمان واردشده معتبر نیست.'
PresentationEntryForm.base_fields['package_quantity'].error_messages['invalid'] = 'یک عدد معتبر وارد کنید.'
for _field in ManualCsvImportForm.base_fields.values():
    _field.error_messages = {**_field.error_messages, **_PERSIAN_ERRORS}
ManualCsvImportForm.base_fields['source_url'].error_messages.update(_PERSIAN_URL_ERRORS)
