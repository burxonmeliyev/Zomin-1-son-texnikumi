"""Super admin panelidagi yo'nalish / fan / guruh formalari."""

from django import forms
from django.contrib.auth import get_user_model
from django.db import transaction

from accounts.forms import BootstrapMixin
from accounts.models import Profil

from .models import MAKS_FAN, MAKS_TALABA, MAKS_YONALISH, Fan, Guruh, Yonalish, sigim_xatolari

User = get_user_model()


def _ism(user):
    p = getattr(user, 'profil', None)
    return p.toliq_ism if p else user.username


class OqituvchilarField(forms.ModelMultipleChoiceField):
    def __init__(self, **kwargs):
        kwargs.setdefault('required', False)
        kwargs.setdefault('widget', forms.CheckboxSelectMultiple)
        super().__init__(queryset=_oqituvchilar(), **kwargs)

    def label_from_instance(self, obj):
        lavozim = obj.profil.lavozim if hasattr(obj, 'profil') else ''
        return f"{_ism(obj)} — {lavozim}" if lavozim else _ism(obj)


class OqituvchiField(forms.ModelChoiceField):
    def __init__(self, **kwargs):
        kwargs.setdefault('required', False)
        kwargs.setdefault('empty_label', "— tanlanmagan —")
        super().__init__(queryset=_oqituvchilar(), **kwargs)

    def label_from_instance(self, obj):
        return _ism(obj)


def _oqituvchilar():
    return (User.objects.filter(profil__rol=Profil.Rol.OQITUVCHI, is_active=True)
            .select_related('profil').order_by('last_name', 'first_name', 'username'))


class TalabalarField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, p):
        if p.oquv_guruhi_id:
            return f"{p.toliq_ism} — hozir: {p.oquv_guruhi.nomi}"
        return p.toliq_ism


class YonalishForm(BootstrapMixin, forms.ModelForm):
    oqituvchilar = OqituvchilarField(label="Yo'nalishga biriktirilgan o'qituvchilar")

    class Meta:
        model = Yonalish
        fields = ['kodi', 'nomi', 'tavsif', 'oqituvchilar', 'faol']
        widgets = {'tavsif': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            n = self.instance.talabalar_soni
            self.fields['nomi'].help_text = f"Talabalar: {n} / {MAKS_TALABA}."
        self._bootstrap()

    def clean(self):
        d = super().clean()
        if not self.instance.pk and Yonalish.objects.count() >= MAKS_YONALISH:
            raise forms.ValidationError(f"Ko'pi bilan {MAKS_YONALISH} ta yo'nalish qo'shiladi.")
        return d


class FanForm(BootstrapMixin, forms.ModelForm):
    oqituvchilar = OqituvchilarField(
        label="Fanga biriktirilgan o'qituvchilar",
        help_text="Belgilangan o'qituvchilar yo'nalish o'qituvchilariga ham avtomatik qo'shiladi.",
    )

    class Meta:
        model = Fan
        fields = ['yonalish', 'nomi', 'kodi', 'soat', 'oqituvchilar']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['yonalish'].empty_label = "— yo'nalishni tanlang —"
        self._bootstrap()

    def clean_yonalish(self):
        y = self.cleaned_data['yonalish']
        if y.fanlar.exclude(pk=self.instance.pk).count() >= MAKS_FAN:
            raise forms.ValidationError(f"Bu yo'nalishda {MAKS_FAN} ta fan bor — bundan ko'p qo'shilmaydi.")
        return y

    @transaction.atomic
    def save(self, commit=True):
        fan = super().save(commit=commit)
        if commit:
            fan.yonalish.oqituvchilar.add(*self.cleaned_data.get('oqituvchilar', []))
        return fan


class GuruhForm(BootstrapMixin, forms.ModelForm):
    rahbar = OqituvchiField(label="Guruh rahbari (kurator)")
    oqituvchilar = OqituvchilarField(label="Guruhga biriktirilgan o'qituvchilar")
    talabalar = TalabalarField(
        label="Talabalar", required=False, widget=forms.CheckboxSelectMultiple,
        queryset=Profil.objects.none(),
        help_text=f"Guruhga ham, yo'nalishga ham ko'pi bilan {MAKS_TALABA} ta talaba kiritiladi.",
    )

    class Meta:
        model = Guruh
        fields = ['nomi', 'yonalish', 'kurs', 'rahbar', 'oqituvchilar']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['yonalish'].empty_label = "— yo'nalishni tanlang —"
        self.fields['talabalar'].queryset = (
            Profil.objects.filter(rol=Profil.Rol.TALABA, user__is_active=True)
            .select_related('user', 'oquv_guruhi').order_by('user__last_name', 'user__first_name'))
        if self.instance.pk:
            idlar = list(self.instance.talabalar.values_list('pk', flat=True))
            self.initial['talabalar'] = idlar
            self.fields['talabalar'].label = f"Talabalar ({len(idlar)} / {MAKS_TALABA})"
        self._bootstrap()

    def clean(self):
        d = super().clean()
        talabalar = d.get('talabalar') or []
        yonalish = d.get('yonalish')
        for xato in sigim_xatolari(self.instance if self.instance.pk else None, yonalish,
                                   [p.pk for p in talabalar]):
            self.add_error('talabalar', xato)
        return d

    @transaction.atomic
    def save(self, commit=True):
        guruh = super().save(commit=True)
        tanlangan = [p.pk for p in self.cleaned_data.get('talabalar') or []]
        Profil.objects.filter(oquv_guruhi=guruh).exclude(pk__in=tanlangan).update(oquv_guruhi=None)
        Profil.objects.filter(pk__in=tanlangan).update(
            oquv_guruhi=guruh, guruh=guruh.nomi, kurs=guruh.kurs, yonalish=guruh.yonalish)
        if guruh.rahbar_id:
            guruh.yonalish.oqituvchilar.add(guruh.rahbar)
        guruh.yonalish.oqituvchilar.add(*self.cleaned_data.get('oqituvchilar', []))
        return guruh
