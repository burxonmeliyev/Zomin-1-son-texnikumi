from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm

from akademik.models import MAKS_TALABA, Guruh, Yonalish, yonalish_talabalari
from core.models import SaytMalumoti

from .models import Profil
from .permissions import profil_olish
from django.utils.translation import gettext_lazy as _

User = get_user_model()

ROL_TANLOVI = forms.RadioSelect(attrs={'class': 'role-input'})


class BootstrapMixin:
    """Barcha maydonlarga mos Bootstrap klasslarini qo'shadi."""

    def _bootstrap(self):
        for nom, maydon in self.fields.items():
            w = maydon.widget
            if isinstance(w, forms.RadioSelect):
                continue
            if isinstance(w, forms.CheckboxInput):
                w.attrs.setdefault('class', 'form-check-input')
            elif isinstance(w, forms.Select):
                w.attrs.setdefault('class', 'form-select')
            else:
                w.attrs.setdefault('class', 'form-control')
            # self._errors — validatsiyani muddatidan oldin ishga tushirmaslik uchun
            if self._errors and nom in self._errors and 'is-invalid' not in w.attrs['class']:
                w.attrs['class'] += ' is-invalid'
                w.attrs['aria-invalid'] = 'true'

    def full_clean(self):
        super().full_clean()
        self._bootstrap()


class RolliKirishForm(BootstrapMixin, AuthenticationForm):
    """Login + parol + rol (talaba / o'qituvchi)."""

    rol = forms.ChoiceField(label=_("Kim sifatida kirasiz?"), choices=Profil.Rol.choices,
                            initial=Profil.Rol.TALABA, widget=ROL_TANLOVI)

    error_messages = {
        'invalid_login': _("Login yoki parol noto'g'ri. Katta-kichik harflarga e'tibor bering."),
        'inactive': _("Bu hisob faol emas. Administratorga murojaat qiling."),
        'notogri_rol': _("Bu hisob «%(rol)s» sifatida ro'yxatdan o'tgan. Yuqorida to'g'ri rolni tanlang."),
    }

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields['username'].label = _("Login")
        self.fields['username'].widget.attrs.update({'placeholder': _("Login"), 'autocomplete': 'username'})
        self.fields['password'].label = _("Parol")
        self.fields['password'].widget.attrs.update({'placeholder': _("Parol"), 'autocomplete': 'current-password'})
        self._bootstrap()

    def clean(self):
        """Brute-force himoyasi: ko'p xato urinishdan keyin login + IP vaqtincha bloklanadi."""
        from core.xavfsizlik import login_blok_qoldi, login_muvaffaqiyat, login_xato

        login = str(self.data.get('username') or '').strip()[:150]
        if self.request is not None:
            qoldi = login_blok_qoldi(self.request, login)
            if qoldi:
                raise forms.ValidationError(
                    _("Juda ko'p muvaffaqiyatsiz urinish. %(daq)s daqiqadan keyin qayta urinib ko'ring.")
                    % {'daq': max(1, round(qoldi / 60))}, code='bloklangan')
        try:
            natija = super().clean()
        except forms.ValidationError as e:
            if self.request is not None and getattr(e, 'code', None) == 'invalid_login':
                login_xato(self.request, login)
            raise
        if self.request is not None and self.get_user():
            login_muvaffaqiyat(self.request, login)
        return natija

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        from superadmin.ruxsatlar import adminmi
        if user.is_superuser or adminmi(user):     # super admin / admin istalgan rol bilan kira oladi
            return
        profil = profil_olish(user)
        if profil.rol != self.cleaned_data.get('rol'):
            raise forms.ValidationError(
                self.error_messages['notogri_rol'], code='notogri_rol',
                params={'rol': profil.get_rol_display()},
            )


class GuruhlarField(forms.ModelMultipleChoiceField):
    """O'qituvchiga biriktiriladigan guruhlar (belgilash katakchalari)."""

    def label_from_instance(self, g):
        return f"{g.nomi} — {g.yonalish.nomi}"


def belgilash_katakchalari():
    return forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input me-2'})


class RoyxatForm(BootstrapMixin, UserCreationForm):
    """Ro'yxatdan o'tish: umumiy maydonlar + rolga qarab qo'shimchalar."""

    rol = forms.ChoiceField(label=_("Kim sifatida ro'yxatdan o'tasiz?"), choices=Profil.Rol.choices,
                            initial=Profil.Rol.TALABA, widget=ROL_TANLOVI)
    last_name = forms.CharField(label=_("Familiya"), max_length=150)
    first_name = forms.CharField(label=_("Ism"), max_length=150)
    otasining_ismi = forms.CharField(label=_("Otasining ismi"), max_length=100, required=False)
    email = forms.EmailField(label=_("Elektron pochta"), required=False)
    telefon = forms.CharField(label=_("Telefon"), max_length=30, required=False)

    yonalish = forms.ModelChoiceField(
        label=_("Yo'nalish"), queryset=Yonalish.objects.none(), required=False,
        empty_label=_("— tanlang —"),
        help_text=_("Diqqat bilan tanlang: keyin faqat administrator o'zgartira oladi."))
    guruh = forms.CharField(label=_("Guruh"), max_length=50, required=False)
    kurs = forms.TypedChoiceField(label=_("Kurs"), choices=[('', _("— tanlang —"))] + list(Profil.Kurs.choices),
                                  coerce=int, empty_value=None, required=False)
    lavozim = forms.CharField(label=_("Lavozim / fan"), max_length=150, required=False)
    oqituvchi_yonalishlar = forms.ModelMultipleChoiceField(
        label=_("Yo'nalish"), queryset=Yonalish.objects.none(), required=False, widget=belgilash_katakchalari(),
        help_text=_("Dars beradigan yo'nalishlaringizni belgilang."))
    oqituvchi_guruhlari = GuruhlarField(
        label=_("Guruh"), queryset=Guruh.objects.none(), required=False, widget=belgilash_katakchalari(),
        help_text=_("Dars beradigan guruhlaringizni belgilang."))

    rozilik = forms.BooleanField(label=_("Kiritilgan ma'lumotlar to'g'riligini tasdiqlayman"))

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username',)
        labels = {'username': _("Login")}
        help_texts = {'username': _("Lotin harflari, raqamlar va @ . + - _ belgilari, 150 tagacha.")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['yonalish'].queryset = Yonalish.objects.filter(faol=True)
        self.fields['oqituvchi_yonalishlar'].queryset = Yonalish.objects.filter(faol=True)
        self.fields['oqituvchi_guruhlari'].queryset = (
            Guruh.objects.filter(yonalish__faol=True).select_related('yonalish'))
        placeholders = {
            'last_name': _("Familiyangiz"), 'first_name': _("Ismingiz"), 'otasining_ismi': _("Otangizning ismi"),
            'email': "pochta@example.uz", 'telefon': "+998 90 123 45 67", 'username': _("masalan: aliyev_a"),
            'guruh': _("masalan: KT-21"), 'lavozim': _("masalan: Informatika fani o'qituvchisi"),
        }
        for nom, matn in placeholders.items():
            self.fields[nom].widget.attrs['placeholder'] = matn
        self.fields['password1'].label = _("Parol")
        self.fields['password2'].label = _("Parolni takrorlang")
        # Django'ning standart izohi o'zbek tilida inglizcha chiqadi — qisqa o'z matnimiz
        self.fields['password1'].help_text = _("Kamida 8 ta belgi. Faqat raqamlardan iborat yoki juda oddiy bo'lmasin.")
        self.fields['password2'].help_text = ''
        self.fields['username'].widget.attrs['autocomplete'] = 'username'
        self.fields['telefon'].widget.attrs['inputmode'] = 'tel'
        for nom in ('password1', 'password2'):
            self.fields[nom].widget.attrs['autocomplete'] = 'new-password'
        self._bootstrap()

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(_("Bu elektron pochta bilan hisob allaqachon mavjud."))
        return email

    def clean(self):
        data = super().clean()
        if data.get('rol') == Profil.Rol.TALABA:
            if not data.get('guruh'):
                self.add_error('guruh', _("Talaba uchun guruhni kiriting."))
            if not data.get('kurs'):
                self.add_error('kurs', _("Talaba uchun kursni tanlang."))
            yonalish = data.get('yonalish')
            # yo'nalish ro'yxatdan o'tgandan keyin alohida sahifada tanlanadi (talaba:yonalish)
            if yonalish is not None and yonalish_talabalari(yonalish).count() >= MAKS_TALABA:
                self.add_error('yonalish', _("Bu yo'nalishda bo'sh o'rin qolmagan. Administratorga murojaat qiling."))
        elif data.get('rol') == Profil.Rol.OQITUVCHI:
            self._oqituvchini_biriktirish(data)
        return data

    def _oqituvchini_biriktirish(self, data):
        """O'qituvchi uchun yo'nalish va guruh majburiy (saytda ular hali kiritilmagan bo'lsa — talab qilinmaydi)."""
        yonalishlar = list(data.get('oqituvchi_yonalishlar') or [])
        guruhlar = list(data.get('oqituvchi_guruhlari') or [])
        if not yonalishlar:
            if 'oqituvchi_yonalishlar' not in self.errors and self.fields['oqituvchi_yonalishlar'].queryset.exists():
                self.add_error('oqituvchi_yonalishlar', _("Yo'nalishni tanlang."))
            return
        mavjud = self.fields['oqituvchi_guruhlari'].queryset.filter(yonalish__in=yonalishlar)
        if 'oqituvchi_guruhlari' in self.errors:
            return
        if any(g.yonalish not in yonalishlar for g in guruhlar):
            self.add_error('oqituvchi_guruhlari', _("Guruh tanlangan yo'nalishga tegishli bo'lishi kerak."))
        elif not guruhlar and mavjud.exists():
            self.add_error('oqituvchi_guruhlari', _("Guruhni tanlang."))

    def save(self, commit=True):
        user = super().save(commit=False)
        d = self.cleaned_data
        user.first_name = d['first_name'].strip()
        user.last_name = d['last_name'].strip()
        user.email = d.get('email', '')
        if commit:
            user.save()
            talaba = d['rol'] == Profil.Rol.TALABA
            Profil.objects.create(
                user=user, rol=d['rol'],
                otasining_ismi=d.get('otasining_ismi', '').strip(),
                telefon=d.get('telefon', '').strip(),
                yonalish=d.get('yonalish') if talaba else None,
                guruh=d.get('guruh', '').strip() if talaba else '',
                kurs=d.get('kurs') if talaba else None,
                lavozim='' if talaba else d.get('lavozim', '').strip(),
                # O'qituvchi: Super admin → Sozlamalar → "avtomatik tasdiqlash" yoqilgan bo'lsa darhol tasdiqlanadi
                tasdiqlangan=talaba or SaytMalumoti.load().oqituvchi_avto_tasdiq,
            )
            if not talaba:
                user.yonalishlar.set(d.get('oqituvchi_yonalishlar') or [])
                user.oqitadigan_guruhlar.set(d.get('oqituvchi_guruhlari') or [])
        return user


class ProfilForm(BootstrapMixin, forms.ModelForm):
    """Kabinetda profilni tahrirlash (rol o'zgartirilmaydi)."""

    last_name = forms.CharField(label=_("Familiya"), max_length=150)
    first_name = forms.CharField(label=_("Ism"), max_length=150)
    email = forms.EmailField(label=_("Elektron pochta"), required=False)

    class Meta:
        model = Profil
        fields = ('otasining_ismi', 'telefon', 'guruh', 'kurs', 'lavozim')

    field_order = ['last_name', 'first_name', 'otasining_ismi', 'email', 'telefon', 'guruh', 'kurs', 'lavozim']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        user = self.instance.user
        self.fields['last_name'].initial = user.last_name
        self.fields['first_name'].initial = user.first_name
        self.fields['email'].initial = user.email
        if self.instance.talabami:
            del self.fields['lavozim']
            self.fields['guruh'].required = True
            self.fields['kurs'].required = True
        else:
            del self.fields['guruh']
            del self.fields['kurs']
        self._bootstrap()

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if email and User.objects.filter(email__iexact=email).exclude(pk=self.instance.user_id).exists():
            raise forms.ValidationError(_("Bu elektron pochta boshqa hisobda ishlatilgan."))
        return email

    def save(self, commit=True):
        profil = super().save(commit=False)
        user = profil.user
        user.last_name = self.cleaned_data['last_name'].strip()
        user.first_name = self.cleaned_data['first_name'].strip()
        user.email = self.cleaned_data.get('email', '')
        if commit:
            user.save(update_fields=['last_name', 'first_name', 'email'])
            profil.save()
        return profil


class ParolForm(BootstrapMixin, PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].label = _("Joriy parol")
        self.fields['new_password1'].label = _("Yangi parol")
        self.fields['new_password2'].label = _("Yangi parolni takrorlang")
        self._bootstrap()
