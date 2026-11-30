from django import forms

from .models import JAVOB_KENGAYTMALARI, JAVOB_MAX_MB, TopshiriqJavobi
from django.utils.translation import gettext_lazy as _


class JavobForm(forms.ModelForm):
    """Talaba topshiriqqa javob yuboradi: matn va/yoki fayl."""

    fayl_ochirish = forms.BooleanField(label=_("Avvalgi faylni olib tashlash"), required=False)

    class Meta:
        model = TopshiriqJavobi
        fields = ['matn', 'fayl']
        widgets = {
            'matn': forms.Textarea(attrs={
                'rows': 7, 'class': 'form-control',
                'placeholder': _("Bajarilgan ish tavsifi, javoblar, xulosa..."),
            }),
            'fayl': forms.ClearableFileInput(attrs={
                'class': 'form-control', 'accept': ','.join('.' + k for k in JAVOB_KENGAYTMALARI),
            }),
        }
        labels = {'matn': _("Javob matni"), 'fayl': _("Fayl (hisobot, rasm, arxiv ...)")}
        help_texts = {
            'fayl': _("Ruxsat etilgan: %(t)s. Eng ko'pi %(mb)s MB.") % {'t': ', '.join(JAVOB_KENGAYTMALARI), 'mb': JAVOB_MAX_MB},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['fayl'].widget = forms.FileInput(attrs=self.fields['fayl'].widget.attrs)
        if not (self.instance.pk and self.instance.fayl):
            del self.fields['fayl_ochirish']

    def clean_fayl(self):
        f = self.cleaned_data.get('fayl')
        if f and hasattr(f, 'size') and f.size > JAVOB_MAX_MB * 1024 * 1024:
            raise forms.ValidationError(_("Fayl %(mb)s MB dan katta bo'lmasligi kerak.") % {'mb': JAVOB_MAX_MB})
        return f

    def clean(self):
        data = super().clean()
        yangi_fayl = self.files.get('fayl')
        fayl_qoladi = bool(yangi_fayl) or (
            self.instance.pk and self.instance.fayl and not data.get('fayl_ochirish')
        )
        if not (data.get('matn') or '').strip() and not fayl_qoladi:
            raise forms.ValidationError(_("Javob matnini yozing yoki fayl biriktiring."))
        return data

    def save(self, commit=True):
        obj = super().save(commit=False)
        if self.cleaned_data.get('fayl_ochirish') and not self.files.get('fayl'):
            obj.fayl = None
        if commit:
            obj.save()
        return obj


class BaholashForm(forms.Form):
    """O'qituvchi javobni baholaydi yoki qayta ishlashga qaytaradi."""

    baho = forms.TypedChoiceField(
        label=_("Baho"), required=False, coerce=int, empty_value=None,
        choices=[('', _('— tanlang —')), *TopshiriqJavobi.Baho.choices],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    ball = forms.IntegerField(
        label=_("Ball"), required=False, min_value=0,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
    )
    izoh = forms.CharField(
        label=_("Izoh (talaba ko'radi)"), required=False,
        widget=forms.Textarea(attrs={'rows': 4, 'class': 'form-control',
                                     'placeholder': _("Yaxshi tomonlari, kamchiliklar, tavsiyalar...")}),
    )

    def __init__(self, *args, max_ball=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.max_ball = max_ball
        if max_ball:
            self.fields['ball'].max_value = max_ball
            self.fields['ball'].widget.attrs['max'] = max_ball
            self.fields['ball'].help_text = _("0 dan %(n)s gacha.") % {'n': max_ball}
        else:
            del self.fields['ball']

    def tekshir(self, amal):
        """amal: 'baholash' yoki 'qaytarish'."""
        if not self.is_valid():
            return False
        if amal == 'baholash' and not self.cleaned_data.get('baho'):
            self.add_error('baho', _("Baholash uchun bahoni tanlang."))
            return False
        ball = self.cleaned_data.get('ball')
        if ball is not None and self.max_ball and ball > self.max_ball:
            self.add_error('ball', _("Ball %(n)s dan oshmasligi kerak.") % {'n': self.max_ball})
            return False
        if amal == 'qaytarish' and not (self.cleaned_data.get('izoh') or '').strip():
            self.add_error('izoh', _("Qaytarish sababini yozing — talaba nimani tuzatishini bilsin."))
            return False
        return True
