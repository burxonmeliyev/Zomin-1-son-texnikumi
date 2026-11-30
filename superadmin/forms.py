import secrets
import string

from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.validators import UnicodeUsernameValidator

from accounts.forms import BootstrapMixin
from accounts.models import Profil
from core.models import SaytMalumoti

User = get_user_model()


def tasodifiy_parol(uzunlik=10):
    """Eslab qolish oson, lekin kuchli parol: harflar + raqamlar (chalkash belgilarsiz)."""
    harflar = ''.join(c for c in string.ascii_letters + string.digits if c not in 'Il1O0o')
    while True:
        p = ''.join(secrets.choice(harflar) for _ in range(uzunlik))
        if any(c.isdigit() for c in p) and any(c.isupper() for c in p) and any(c.islower() for c in p):
            return p


class FoydalanuvchiForm(BootstrapMixin, forms.Form):
    """Foydalanuvchi qo'shish va tahrirlash (User + Profil bitta formada)."""

    rol = forms.ChoiceField(label="Rol", choices=Profil.Rol.choices,
                            widget=forms.RadioSelect(attrs={'class': 'role-input'}))
    last_name = forms.CharField(label="Familiya", max_length=150)
    first_name = forms.CharField(label="Ism", max_length=150)
    otasining_ismi = forms.CharField(label="Otasining ismi", max_length=100, required=False)
    username = forms.CharField(label="Login", max_length=150, validators=[UnicodeUsernameValidator()],
                               help_text="Lotin harflari, raqamlar va @ . + - _")
    email = forms.EmailField(label="Elektron pochta", required=False)
    telefon = forms.CharField(label="Telefon", max_length=30, required=False)

    guruh = forms.CharField(label="Guruh", max_length=50, required=False)
    kurs = forms.TypedChoiceField(label="Kurs", choices=[('', "— tanlang —")] + list(Profil.Kurs.choices),
                                  coerce=int, empty_value=None, required=False)
    lavozim = forms.CharField(label="Lavozim / fan", max_length=150, required=False)

    tasdiqlangan = forms.BooleanField(label="O'qituvchi tasdiqlangan (o'qituvchi paneliga kira oladi)",
                                      required=False, initial=True)
    is_active = forms.BooleanField(label="Hisob faol (o'chirilsa — tizimga kira olmaydi)",
                                   required=False, initial=True)
    is_superuser = forms.BooleanField(label="Super admin (barcha huquqlar)", required=False)

    parol1 = forms.CharField(label="Parol", required=False, strip=False,
                             widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    parol2 = forms.CharField(label="Parolni takrorlang", required=False, strip=False,
                             widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))

    def __init__(self, *args, user=None, joriy_admin=None, **kwargs):
        self.user = user
        self.joriy_admin = joriy_admin
        if user is not None and 'initial' not in kwargs:
            p = getattr(user, 'profil', None)
            kwargs['initial'] = {
                'rol': p.rol if p else Profil.Rol.TALABA,
                'last_name': user.last_name, 'first_name': user.first_name, 'username': user.username,
                'email': user.email, 'is_active': user.is_active, 'is_superuser': user.is_superuser,
                'otasining_ismi': p.otasining_ismi if p else '', 'telefon': p.telefon if p else '',
                'guruh': p.guruh if p else '', 'kurs': p.kurs if p else None,
                'lavozim': p.lavozim if p else '', 'tasdiqlangan': p.tasdiqlangan if p else True,
            }
        super().__init__(*args, **kwargs)
        if user is None:
            self.fields['parol1'].required = True
            self.fields['parol2'].required = True
            self.fields['parol1'].help_text = "Kamida 8 belgi. Foydalanuvchiga xavfsiz yo'l bilan yetkazing."
        else:
            self.fields['parol1'].label = "Yangi parol (ixtiyoriy)"
            self.fields['parol1'].help_text = "Bo'sh qoldirilsa, parol o'zgarmaydi."
        if user is not None and joriy_admin is not None and user.pk == joriy_admin.pk:
            # O'zini bloklash / super admin huquqini olib tashlashning oldini olish
            self.fields['is_active'].disabled = True
            self.fields['is_superuser'].disabled = True
            self.fields['is_active'].help_text = "O'z hisobingizni bloklay olmaysiz."
        self._bootstrap()

    def clean_username(self):
        u = self.cleaned_data['username'].strip()
        qs = User.objects.filter(username__iexact=u)
        if self.user is not None:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            raise forms.ValidationError("Bu login band. Boshqasini tanlang.")
        return u

    def clean_email(self):
        e = self.cleaned_data.get('email', '').strip().lower()
        if e:
            qs = User.objects.filter(email__iexact=e)
            if self.user is not None:
                qs = qs.exclude(pk=self.user.pk)
            if qs.exists():
                raise forms.ValidationError("Bu elektron pochta boshqa hisobda ishlatilgan.")
        return e

    def clean(self):
        d = super().clean()
        if d.get('rol') == Profil.Rol.TALABA and not d.get('is_superuser'):
            if not d.get('guruh'):
                self.add_error('guruh', "Talaba uchun guruhni kiriting.")
            if not d.get('kurs'):
                self.add_error('kurs', "Talaba uchun kursni tanlang.")
        p1, p2 = d.get('parol1'), d.get('parol2')
        if p1 or p2:
            if p1 != p2:
                self.add_error('parol2', "Parollar bir xil emas.")
            else:
                try:
                    password_validation.validate_password(p1, self.user)
                except forms.ValidationError as e:
                    self.add_error('parol1', e)
        # Oxirgi super adminni olib tashlashga yo'l qo'ymaslik
        if self.user is not None and self.user.is_superuser and not d.get('is_superuser', True):
            if not User.objects.filter(is_superuser=True, is_active=True).exclude(pk=self.user.pk).exists():
                self.add_error('is_superuser', "Bu oxirgi super admin — huquqini olib tashlab bo'lmaydi.")
        return d

    def save(self):
        d = self.cleaned_data
        user = self.user or User()
        user.username = d['username']
        user.first_name = d['first_name'].strip()
        user.last_name = d['last_name'].strip()
        user.email = d.get('email', '')
        if not self.fields['is_active'].disabled:
            user.is_active = d.get('is_active', True)
        if not self.fields['is_superuser'].disabled:
            user.is_superuser = d.get('is_superuser', False)
        if user.is_superuser:
            user.is_staff = True
        if d.get('parol1'):
            user.set_password(d['parol1'])
        user.save()

        talaba = d['rol'] == Profil.Rol.TALABA
        profil, _ = Profil.objects.get_or_create(user=user, defaults={'rol': d['rol']})
        profil.rol = d['rol']
        profil.otasining_ismi = d.get('otasining_ismi', '').strip()
        profil.telefon = d.get('telefon', '').strip()
        profil.guruh = d.get('guruh', '').strip() if talaba else ''
        profil.kurs = d.get('kurs') if talaba else None
        profil.lavozim = '' if talaba else d.get('lavozim', '').strip()
        profil.tasdiqlangan = True if talaba else bool(d.get('tasdiqlangan'))
        profil.save()      # signal: o'qituvchi huquqlari (is_staff + guruh)
        return user


class ParolForm(BootstrapMixin, forms.Form):
    tasodifiy = forms.BooleanField(label="Tasodifiy kuchli parol yaratish", required=False, initial=True)
    parol1 = forms.CharField(label="Yangi parol", required=False, strip=False,
                             widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    parol2 = forms.CharField(label="Parolni takrorlang", required=False, strip=False,
                             widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self._bootstrap()

    def clean(self):
        d = super().clean()
        if d.get('tasodifiy'):
            d['yangi'] = tasodifiy_parol()
            return d
        p1, p2 = d.get('parol1'), d.get('parol2')
        if not p1:
            self.add_error('parol1', "Parolni kiriting yoki «Tasodifiy parol»ni belgilang.")
        elif p1 != p2:
            self.add_error('parol2', "Parollar bir xil emas.")
        else:
            try:
                password_validation.validate_password(p1, self.user)
            except forms.ValidationError as e:
                self.add_error('parol1', e)
        d['yangi'] = p1
        return d


class SaytForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = SaytMalumoti
        fields = '__all__'
        widgets = {
            'muallif_haqida': forms.Textarea(attrs={'rows': 4}),
            'tavsif': forms.Textarea(attrs={'rows': 4}),
        }

    GURUHLAR = [
        ("Ta'lim muassasasi", 'bi-bank', ['muassasa_nomi', 'muassasa_qisqa_nomi', 'logotip', 'viloyat', 'tuman',
                                          'manzil', 'xarita_havolasi', 'telefon', 'telefon_2', 'email', 'email_2',
                                          'telegram', 'telegram_2', 'veb_sayt', 'ish_vaqti']),
        ("Muallif", 'bi-person-badge', ['muallif_fish', 'muallif_lavozimi', 'muallif_rasmi',
                                         'muallif_tajribasi', 'muallif_haqida']),
        ("Raqamli resurs", 'bi-journal-bookmark', ['fan_nomi', 'talim_darajasi', 'fan_turi', 'nominatsiya',
                                                    'soat_hajmi', 'kredit', 'oquv_yili', 'tavsif', 'hero_rasm']),
        ("Mutaxassislik", 'bi-pc-display', ['talim_yonalishi', 'mutaxassislik_kodi', 'mutaxassislik_nomi',
                                             'kvalifikatsiya', 'modul_kodi', 'prerekvizit', 'korekvizit']),
        ("Ko'rik-tanlov", 'bi-award', ['tanlov_nomi', 'tanlov_yili']),
        ("Tizim", 'bi-toggles', ['oqituvchi_avto_tasdiq', 'royxatdan_otish_ochiq']),
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ('logotip', 'muallif_rasmi', 'hero_rasm'):
            self.fields[nom].widget.attrs['accept'] = 'image/*'
        self._bootstrap()

    def guruhlar(self):
        return [(nom, ikonka, [self[f] for f in maydonlar if f in self.fields])
                for nom, ikonka, maydonlar in self.GURUHLAR]
