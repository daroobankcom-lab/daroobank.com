"""Staff forms for typed statements, citations, source checks and reviewer qualifications."""
from django import forms

from daroobank.forms import ExplicitBooleanField, RawControlsMixin, RawMultilineControlsMixin

from .forms import ReferenceForm
from .models import ClinicalReviewerQualification
from .qualifications import PROFESSION_LABELS_FA, validate_qualification_inputs
from .services import HASH, MAX_PK, DraftError
from .statements import (MAX_BODY_LENGTH, MAX_LABEL_LENGTH, OUTCOME_LABELS_FA, SECTION_LABELS_FA, STATEMENT_FIELDS,
                         STATUS_LABELS_FA, validate_statement)

EMPTY = [('', 'انتخاب کنید')]


class _HashChecksMixin:
    hash_fields = ()

    def clean(self):
        data = super().clean()
        for key in self.hash_fields:
            if key in data and not HASH.fullmatch(data[key]):
                self.add_error(key, 'شناسه معتبر نیست.')
        return data


class StatementForm(_HashChecksMixin, RawControlsMixin, RawMultilineControlsMixin, forms.Form):
    raw_control_fields = ('section', 'evidence_status', 'population', 'counterpart',
                          'expected_draft_hash', 'expected_evidence_hash')
    raw_multiline_control_fields = ('body',)
    hash_fields = ('expected_draft_hash', 'expected_evidence_hash')
    section = forms.ChoiceField(label='بخش بالینی', choices=EMPTY + list(SECTION_LABELS_FA.items()))
    evidence_status = forms.ChoiceField(label='وضعیت شواهد', choices=EMPTY + list(STATUS_LABELS_FA.items()))
    counterpart = forms.CharField(label='طرف مقابل تداخل (فقط برای بخش تداخل‌ها)', max_length=MAX_LABEL_LENGTH, required=False)
    population = forms.CharField(label='گروه بیماران یا محدوده (فقط نام گروه، بدون توصیه یا نتیجه‌گیری؛ برای مقدار مصرف و گروه‌های خاص الزامی)',
                                 max_length=MAX_LABEL_LENGTH, required=False)
    body = forms.CharField(label='متن گزاره (برای «ارزیابی‌نشده» و «نامشخص» خالی بماند)', max_length=MAX_BODY_LENGTH,
                           required=False, widget=forms.Textarea(attrs={'rows': 5}))
    ai_assisted = ExplicitBooleanField(label='در نگارش این گزاره از ابزار هوش مصنوعی استفاده شده است.', required=False)
    synthetic_ack = ExplicitBooleanField(label='فقط اطلاعات ساختگی، غیرمحرمانه و بدون اطلاعات بیمار وارد می‌کنم.')
    expected_draft_hash = forms.CharField(max_length=64, widget=forms.HiddenInput)
    expected_evidence_hash = forms.CharField(max_length=64, widget=forms.HiddenInput)

    def clean(self):
        data = super().clean()
        if all(key in data for key in STATEMENT_FIELDS):
            try:
                validate_statement({key: data[key] for key in STATEMENT_FIELDS})
            except DraftError as exc:
                raise forms.ValidationError(str(exc)) from exc
        return data


class CitationForm(ReferenceForm):
    """Same source fields as a supplementary reference, bound to one statement."""
    raw_control_fields = ReferenceForm.raw_control_fields + ('expected_statement_hash',)
    expected_draft_hash = None
    raw_control_fields = tuple(name for name in raw_control_fields if name != 'expected_draft_hash')
    expected_statement_hash = forms.CharField(max_length=64, widget=forms.HiddenInput)

    def clean_expected_statement_hash(self):
        value = self.cleaned_data['expected_statement_hash']
        if not HASH.fullmatch(value):
            raise forms.ValidationError('شناسه گزاره معتبر نیست.')
        return value


class CitationCheckForm(_HashChecksMixin, RawControlsMixin, RawMultilineControlsMixin, forms.Form):
    raw_control_fields = ('outcome', 'expected_citation_hash', 'expected_check_id')
    raw_multiline_control_fields = ('note',)
    hash_fields = ('expected_citation_hash',)
    outcome = forms.ChoiceField(label='نتیجه باز کردن منبع', choices=EMPTY + list(OUTCOME_LABELS_FA.items()))
    note = forms.CharField(label='آنچه در محل ذکرشده دیدید', min_length=12, max_length=1000,
                           widget=forms.Textarea(attrs={'rows': 4}))
    opened_ack = ExplicitBooleanField(label='خودم برای باز کردن منبع در محل ذکرشده اقدام کردم.')
    expected_citation_hash = forms.CharField(max_length=64, widget=forms.HiddenInput)
    expected_check_id = forms.IntegerField(min_value=0, max_value=MAX_PK, widget=forms.HiddenInput)


class QualificationForm(RawControlsMixin, RawMultilineControlsMixin, forms.Form):
    raw_control_fields = ('profession', 'decision', 'valid_until', 'expected_entry_id')
    raw_multiline_control_fields = ('basis',)
    decision = forms.ChoiceField(label='تصمیم', choices=EMPTY + [
        (ClinicalReviewerQualification.RECOGNIZED, 'ثبت یا تمدید صلاحیت'),
        (ClinicalReviewerQualification.WITHDRAWN, 'لغو صلاحیت')])
    profession = forms.ChoiceField(label='حرفه', choices=EMPTY + list(PROFESSION_LABELS_FA.items()))
    valid_until = forms.DateField(label='پایان اعتبار (میلادی، فقط برای ثبت یا تمدید)', input_formats=['%Y-%m-%d'],
                                  required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    basis = forms.CharField(label='مبنای بررسی (چه مدرکی و چگونه بررسی شد؛ بدون شماره یا تصویر مدرک)', min_length=12,
                            max_length=1000, widget=forms.Textarea(attrs={'rows': 4}))
    expected_entry_id = forms.IntegerField(min_value=0, max_value=MAX_PK, widget=forms.HiddenInput)

    def clean(self):
        data = super().clean()
        if all(key in data for key in ('profession', 'decision', 'basis', 'valid_until')):
            try:
                data['basis'] = validate_qualification_inputs(data['profession'], data['decision'], data['basis'],
                                                              data['valid_until'])
            except DraftError as exc:
                raise forms.ValidationError(str(exc)) from exc
        return data
