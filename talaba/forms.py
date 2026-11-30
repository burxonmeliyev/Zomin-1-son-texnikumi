from django import forms

from .models import JAVOB_KENGAYTMALARI, JAVOB_MAX_MB, TopshiriqJavobi


class JavobForm(forms.ModelForm):
    """Talaba topshiriqqa javob yuboradi: matn va/yoki fayl."""

    fayl_ochirish = forms.BooleanField(label="Avvalgi faylni olib tashlash", required=False)

    class Meta:
        model = TopshiriqJavobi
        fields = ['matn', 'fayl']
        widgets = {
            'matn': forms.Textarea(attrs={
                'rows': 7, 'class': 'form-control',
                'placeholder': "Bajarilgan ish tavsifi, javoblar, xulosa...",
            }),
            'fayl': forms.ClearableFileInput(attrs={
                'class': 'form-control', 'accept': ','.join('.' + k for k in JAVOB_KENGAYTMALARI),
            }),
        }
        labels = {'matn': "Javob matni", 'fayl': "Fayl (hisobot, rasm, arxiv ...)"}
        help_texts = {
            'fayl': f"Ruxsat etilgan: {', '.join(JAVOB_KENGAYTMALARI)}. Eng ko'pi {JAVOB_MAX_MB} MB.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['fayl'].widget = forms.FileInput(attrs=self.fields['fayl'].widget.attrs)
        if not (self.instance.pk and self.instance.fayl):
            del self.fields['fayl_ochirish']

    def clean_fayl(self):
        f = self.cleaned_data.get('fayl')
        if f and hasattr(f, 'size') and f.size > JAVOB_MAX_MB * 1024 * 1024:
            raise forms.ValidationError(f"Fayl {JAVOB_MAX_MB} MB dan katta bo'lmasligi kerak.")
        return f

    def clean(self):
        data = super().clean()
        yangi_fayl = self.files.get('fayl')
        fayl_qoladi = bool(yangi_fayl) or (
            self.instance.pk and self.instance.fayl and not data.get('fayl_ochirish')
        )
        if not (data.get('matn') or '').strip() and not fayl_qoladi:
            raise forms.ValidationError("Javob matnini yozing yoki fayl biriktiring.")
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
        label="Baho", required=False, coerce=int, empty_value=None,
        choices=[('', '— tanlang —'), *TopshiriqJavobi.Baho.choices],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    ball = forms.IntegerField(
        label="Ball", required=False, min_value=0,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
    )
    izoh = forms.CharField(
        label="Izoh (talaba ko'radi)", required=False,
        widget=forms.Textarea(attrs={'rows': 4, 'class': 'form-control',
                                     'placeholder': "Yaxshi tomonlari, kamchiliklar, tavsiyalar..."}),
    )

    def __init__(self, *args, max_ball=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.max_ball = max_ball
        if max_ball:
            self.fields['ball'].max_value = max_ball
            self.fields['ball'].widget.attrs['max'] = max_ball
            self.fields['ball'].help_text = f"0 dan {max_ball} gacha."
        else:
            del self.fields['ball']

    def tekshir(self, amal):
        """amal: 'baholash' yoki 'qaytarish'."""
        if not self.is_valid():
            return False
        if amal == 'baholash' and not self.cleaned_data.get('baho'):
            self.add_error('baho', "Baholash uchun bahoni tanlang.")
            return False
        ball = self.cleaned_data.get('ball')
        if ball is not None and self.max_ball and ball > self.max_ball:
            self.add_error('ball', f"Ball {self.max_ball} dan oshmasligi kerak.")
            return False
        if amal == 'qaytarish' and not (self.cleaned_data.get('izoh') or '').strip():
            self.add_error('izoh', "Qaytarish sababini yozing — talaba nimani tuzatishini bilsin.")
            return False
        return True
