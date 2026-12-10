import secrets
import string

from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.utils import timezone

from accounts.forms import BootstrapMixin, GuruhlarField, belgilash_katakchalari
from accounts.models import Profil
from akademik.models import MAKS_TALABA, Guruh, Yonalish, sigim_xatolari, yonalish_talabalari
from core.models import SaytMalumoti

from .models import AdminRuxsati
from .ruxsatlar import RUXSAT_GURUHLARI, RUXSATLAR, adminmi, foydalanuvchi_ruxsatlari, toldirish

User = get_user_model()

ADMIN, SUPERADMIN = 'admin', 'superadmin'
HISOB_TURLARI = list(Profil.Rol.choices) + [(ADMIN, "Admin"), (SUPERADMIN, "Super admin")]


def tasodifiy_parol(uzunlik=10):
    """Eslab qolish oson, lekin kuchli parol: harflar + raqamlar (chalkash belgilarsiz)."""
    harflar = ''.join(c for c in string.ascii_letters + string.digits if c not in 'Il1O0o')
    while True:
        p = ''.join(secrets.choice(harflar) for _ in range(uzunlik))
        if any(c.isdigit() for c in p) and any(c.isupper() for c in p) and any(c.islower() for c in p):
            return p


class FoydalanuvchiForm(BootstrapMixin, forms.Form):
    """
    Foydalanuvchi qo'shish va tahrirlash (User + Profil + admin ruxsatlari bitta formada).
    Admin va super adminni faqat super admin tayinlay oladi.
    """

    rol = forms.ChoiceField(label="Hisob turi", choices=HISOB_TURLARI,
                            widget=forms.RadioSelect(attrs={'class': 'role-input'}))
    last_name = forms.CharField(label="Familiya", max_length=150)
    first_name = forms.CharField(label="Ism", max_length=150)
    otasining_ismi = forms.CharField(label="Otasining ismi", max_length=100, required=False)
    username = forms.CharField(label="Login", max_length=150, validators=[UnicodeUsernameValidator()],
                               help_text="Lotin harflari, raqamlar va @ . + - _")
    email = forms.EmailField(label="Elektron pochta", required=False)
    telefon = forms.CharField(label="Telefon", max_length=30, required=False)

    yonalish = forms.ModelChoiceField(
        label="Yo'nalish", queryset=Yonalish.objects.order_by('nomi'), required=False,
        empty_label="— tanlanmagan —",
        help_text="Quyida o'quv guruhi kiritilsa, guruhning yo'nalishi qo'llanadi.")
    guruh = forms.CharField(label="Guruh", max_length=50, required=False,
                            widget=forms.TextInput(attrs={'list': 'guruhlar-royxati', 'autocomplete': 'off'}),
                            help_text="Super admin panelida shakllantirilgan guruh nomi kiritilsa, talaba shu "
                                      "guruhga biriktiriladi (guruh va yo'nalishga ko'pi bilan 35 ta talaba).")
    kurs = forms.TypedChoiceField(label="Kurs", choices=[('', "— tanlang —")] + list(Profil.Kurs.choices),
                                  coerce=int, empty_value=None, required=False)
    lavozim = forms.CharField(label="Lavozim / fan", max_length=150, required=False)

    oqituvchi_yonalishlar = forms.ModelMultipleChoiceField(
        label="Biriktirilgan yo'nalishlar", queryset=Yonalish.objects.order_by('nomi'), required=False,
        widget=belgilash_katakchalari(),
        help_text="O'qituvchi o'qituvchi panelida faqat shu yo'nalishlarning fanlarini boshqaradi.")
    oqituvchi_guruhlari = GuruhlarField(
        label="Biriktirilgan guruhlar", queryset=Guruh.objects.select_related('yonalish').order_by('nomi'),
        required=False, widget=belgilash_katakchalari(),
        help_text="Guruh belgilansa, uning yo'nalishi ham o'qituvchiga biriktiriladi.")

    tasdiqlangan = forms.BooleanField(label="O'qituvchi paneliga kira oladi (tasdiqlangan)",
                                      required=False, initial=True)
    is_active = forms.BooleanField(label="Hisob faol (belgi olib tashlansa — bloklanadi, tizimga kira olmaydi)",
                                   required=False, initial=True)

    ruxsatlar = forms.MultipleChoiceField(
        label="Admin ruxsatlari", required=False, choices=list(RUXSATLAR.items()),
        widget=forms.CheckboxSelectMultiple,
    )
    ruxsat_tasdiq = forms.BooleanField(
        label="Belgilangan ruxsatlarni tekshirdim va tasdiqlayman", required=False,
    )

    parol1 = forms.CharField(label="Parol", required=False, strip=False,
                             widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    parol2 = forms.CharField(label="Parolni takrorlang", required=False, strip=False,
                             widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))

    def __init__(self, *args, user=None, joriy_admin=None, **kwargs):
        self.user = user
        self.joriy_admin = joriy_admin
        self.admin_yozuvi = user.admin_ruxsati if user is not None and adminmi(user) else None
        if user is not None and 'initial' not in kwargs:
            p = getattr(user, 'profil', None)
            rol = (SUPERADMIN if user.is_superuser else ADMIN if self.admin_yozuvi
                   else (p.rol if p else Profil.Rol.TALABA))
            kwargs['initial'] = {
                'rol': rol,
                'last_name': user.last_name, 'first_name': user.first_name, 'username': user.username,
                'email': user.email, 'is_active': user.is_active,
                'otasining_ismi': p.otasining_ismi if p else '', 'telefon': p.telefon if p else '',
                'yonalish': p.joriy_yonalish if p else None,
                'guruh': p.guruh if p else '', 'kurs': p.kurs if p else None,
                'lavozim': p.lavozim if p else '', 'tasdiqlangan': p.tasdiqlangan if p else True,
                'ruxsatlar': list(self.admin_yozuvi.ruxsatlar) if self.admin_yozuvi else [],
                'oqituvchi_yonalishlar': list(user.yonalishlar.all()),
                'oqituvchi_guruhlari': list(user.oqitadigan_guruhlar.all()),
            }
        super().__init__(*args, **kwargs)
        if joriy_admin is not None and not joriy_admin.is_superuser:
            # Oddiy admin faqat talaba va o'qituvchi qo'sha oladi
            self.fields['rol'].choices = list(Profil.Rol.choices)
        if user is None:
            self.fields['parol1'].required = True
            self.fields['parol2'].required = True
            self.fields['parol1'].help_text = "Kamida 8 belgi. Foydalanuvchiga xavfsiz yo'l bilan yetkazing."
        else:
            self.fields['parol1'].label = "Yangi parol (ixtiyoriy)"
            self.fields['parol1'].help_text = "Bo'sh qoldirilsa, parol o'zgarmaydi."
        # Admin faqat o'ziga berilgan ruxsatlar doirasidagi maydonlarni o'zgartira oladi
        ruxsat = foydalanuvchi_ruxsatlari(joriy_admin) if joriy_admin is not None else frozenset(RUXSATLAR)
        if user is not None and 'foyd_parol' not in ruxsat:
            for nom in ('parol1', 'parol2'):
                self.fields[nom].disabled = True
                self.fields[nom].required = False
            self.fields['parol1'].help_text = "Parolni o'zgartirish uchun «Parolni tiklash» ruxsati kerak."
        if 'foyd_bloklash' not in ruxsat:
            self.fields['is_active'].disabled = True
            self.fields['is_active'].help_text = "Bloklash uchun «Bloklash / faollashtirish» ruxsati kerak."
        if 'foyd_tasdiqlash' not in ruxsat:
            self.fields['tasdiqlangan'].disabled = True
            self.fields['tasdiqlangan'].help_text = "O'qituvchini tasdiqlash uchun alohida ruxsat kerak."
        if user is not None and joriy_admin is not None and user.pk == joriy_admin.pk:
            # O'zini bloklash / huquqini pasaytirishning oldini olish
            self.fields['is_active'].disabled = True
            self.fields['rol'].disabled = True
            self.fields['is_active'].help_text = "O'z hisobingizni bloklay olmaysiz."
            self.fields['rol'].help_text = "O'z hisob turingizni o'zgartira olmaysiz."
        self._bootstrap()

    def ruxsat_guruhlari(self):
        """Shablon uchun: ruxsatlar guruhlab, belgilangan holati bilan."""
        tanlangan = set(self['ruxsatlar'].value() or [])
        return [
            {'nomi': nomi, 'ikonka': ikonka,
             'bandlar': [{'kod': kod, 'nomi': n, 'izoh': izoh, 'belgilangan': kod in tanlangan}
                         for kod, n, izoh in royxat]}
            for nomi, ikonka, royxat in RUXSAT_GURUHLARI
        ]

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
        rol = d.get('rol')
        if rol == Profil.Rol.TALABA:
            if not d.get('guruh'):
                self.add_error('guruh', "Talaba uchun guruhni kiriting.")
            if not d.get('kurs'):
                self.add_error('kurs', "Talaba uchun kursni tanlang.")
            self._oquv_guruhini_tekshirish(d)
            self._yonalishni_tekshirish(d)
        if rol == ADMIN and not self.fields['rol'].disabled:
            d['ruxsatlar'] = toldirish(d.get('ruxsatlar') or [])
            if not d['ruxsatlar']:
                self.add_error('ruxsatlar', "Admin uchun kamida bitta ruxsatni belgilang.")
            elif not d.get('ruxsat_tasdiq'):
                self.add_error('ruxsat_tasdiq', "Ruxsatlarni tekshirib, tasdiqlash belgisini qo'ying.")
        p1, p2 = d.get('parol1'), d.get('parol2')
        if (p1 or p2) and not self.fields['parol1'].disabled:
            if p1 != p2:
                self.add_error('parol2', "Parollar bir xil emas.")
            else:
                try:
                    password_validation.validate_password(p1, self.user)
                except forms.ValidationError as e:
                    self.add_error('parol1', e)
        # Oxirgi super adminni olib tashlashga yo'l qo'ymaslik
        if self.user is not None and self.user.is_superuser and rol and rol != SUPERADMIN:
            if not User.objects.filter(is_superuser=True, is_active=True).exclude(pk=self.user.pk).exists():
                self.add_error('rol', "Bu oxirgi super admin — hisob turini o'zgartirib bo'lmaydi.")
        return d

    def guruh_nomlari(self):
        return list(Guruh.objects.values_list('nomi', flat=True))

    def _oquv_guruhini_tekshirish(self, d):
        """Guruh nomi mavjud o'quv guruhiga mos kelsa — 35 talik cheklovni tekshirish."""
        nomi = (d.get('guruh') or '').strip()
        g = Guruh.objects.select_related('yonalish').filter(nomi__iexact=nomi).first() if nomi else None
        d['oquv_guruhi'] = g
        if g is None:
            return
        profil = getattr(self.user, 'profil', None) if self.user is not None else None
        if profil is not None and profil.oquv_guruhi_id == g.pk:
            return
        idlar = list(g.talabalar.values_list('pk', flat=True))
        idlar.append(profil.pk if profil is not None else 0)    # 0 — hali yaratilmagan talaba
        for xato in sigim_xatolari(g, g.yonalish, idlar):
            self.add_error('guruh', xato)

    def _yonalishni_tekshirish(self, d):
        """Guruhsiz talaba yangi yo'nalishga o'tkazilsa — 35 talik cheklov."""
        yonalish = d.get('yonalish')
        if d.get('oquv_guruhi') or yonalish is None:
            return
        profil = getattr(self.user, 'profil', None) if self.user is not None else None
        if profil is not None and profil.joriy_yonalish == yonalish:
            return
        if yonalish_talabalari(yonalish).count() >= MAKS_TALABA:
            self.add_error('yonalish', f"Bu yo'nalishda {MAKS_TALABA} ta talaba bor.")

    def save(self):
        d = self.cleaned_data
        rol = d['rol']
        user = self.user or User()
        user.username = d['username']
        user.first_name = d['first_name'].strip()
        user.last_name = d['last_name'].strip()
        user.email = d.get('email', '')
        if not self.fields['is_active'].disabled:
            user.is_active = d.get('is_active', True)
        elif self.user is None:
            user.is_active = True
        if not self.fields['rol'].disabled:
            user.is_superuser = rol == SUPERADMIN
        if user.is_superuser:
            user.is_staff = True
        if d.get('parol1') and not self.fields['parol1'].disabled:
            user.set_password(d['parol1'])
        user.save()

        talaba = rol == Profil.Rol.TALABA
        profil_rol = Profil.Rol.TALABA if talaba else Profil.Rol.OQITUVCHI
        profil, yangi_profil = Profil.objects.get_or_create(user=user, defaults={'rol': profil_rol})
        profil.rol = profil_rol
        profil.otasining_ismi = d.get('otasining_ismi', '').strip()
        profil.telefon = d.get('telefon', '').strip()
        oquv_guruhi = d.get('oquv_guruhi') if talaba else None
        profil.oquv_guruhi = oquv_guruhi
        profil.yonalish = (oquv_guruhi.yonalish if oquv_guruhi else d.get('yonalish')) if talaba else None
        profil.guruh = (oquv_guruhi.nomi if oquv_guruhi else d.get('guruh', '').strip()) if talaba else ''
        profil.kurs = (oquv_guruhi.kurs if oquv_guruhi else d.get('kurs')) if talaba else None
        profil.lavozim = '' if talaba else d.get('lavozim', '').strip()
        if talaba or rol == SUPERADMIN:
            profil.tasdiqlangan = True
        elif not self.fields['tasdiqlangan'].disabled:
            profil.tasdiqlangan = bool(d.get('tasdiqlangan'))
        elif yangi_profil or self.user is None:
            profil.tasdiqlangan = False         # ruxsatsiz admin o'qituvchini tasdiqlay olmaydi
        profil.save()      # signal: o'qituvchi huquqlari (is_staff + guruh)

        if rol == Profil.Rol.OQITUVCHI:
            guruhlar = list(d.get('oqituvchi_guruhlari') or [])
            user.yonalishlar.set({*(d.get('oqituvchi_yonalishlar') or []), *(g.yonalish for g in guruhlar)})
            user.oqitadigan_guruhlar.set(guruhlar)
        elif talaba:
            user.yonalishlar.clear()
            user.oqitadigan_guruhlar.clear()

        if not self.fields['rol'].disabled:
            self._admin_ruxsatini_saqlash(user, rol, d)
        return user

    def _admin_ruxsatini_saqlash(self, user, rol, d):
        if rol != ADMIN:
            AdminRuxsati.objects.filter(user=user).delete()
            return
        yozuv, yangi = AdminRuxsati.objects.get_or_create(user=user)
        if yangi or yozuv.ruxsatlar != d['ruxsatlar']:
            yozuv.ruxsatlar = d['ruxsatlar']
            yozuv.tasdiqlagan = self.joriy_admin
            yozuv.tasdiqlangan_vaqt = timezone.now()
            yozuv.save()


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
        ("Testlar", 'bi-ui-checks', ['test_urinish_limiti', 'test_vaqti', 'test_aralashtirish',
                                     'test_javoblarni_korsatish']),
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ('logotip', 'muallif_rasmi', 'hero_rasm'):
            self.fields[nom].widget.attrs['accept'] = 'image/*'
        self._bootstrap()

    def guruhlar(self):
        return [(nom, ikonka, [self[f] for f in maydonlar if f in self.fields])
                for nom, ikonka, maydonlar in self.GURUHLAR]
