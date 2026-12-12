from django.core.validators import URLValidator
from django import forms
from django.db.models import Max

from accounts.forms import BootstrapMixin
from core.models import BahoTopshirigi
from courses.models import (
    Adabiyot, AmaliyMashq, Atama, BaholashIndikatori, BaholashKriteriyasi, ImtihonTalabi,
    Material, Mavzu, Modul, OqitishNatijasi,
)
from courses.bolimlar import BOLIMLAR
from courses.widgets import BoyMatnWidget

MAX_FAYL_MB = 300


def matn_maydon(qator=3, placeholder=''):
    return forms.Textarea(attrs={'rows': qator, 'placeholder': placeholder})


class _Asos(BootstrapMixin):
    def _tayyorla(self):
        self._bootstrap()


# --------------------------------------------------------------------------
class ModulForm(_Asos, forms.ModelForm):
    class Meta:
        model = Modul
        fields = [
            'mutaxassislik_kodi', 'mutaxassislik_nomi', 'kvalifikatsiya',
            'modul_turi', 'modul_kodi', 'modul_nomi', 'hajmi', 'kredit', 'davomiyligi',
            'prerekvizit', 'korekvizit',
            'nazariy_soat', 'amaliy_soat', 'laboratoriya_soat', 'ishlab_chiqarish_soat', 'mustaqil_soat',
            'mazmuni', 'oqitish_shakllari', 'oqitish_usullari',
            'tuzuvchi', 'taqrizchi', 'namunaviy_dastur_asosi', 'tasdiqlagan',
        ]
        widgets = {
            'mazmuni': matn_maydon(5), 'oqitish_shakllari': matn_maydon(4, "Har biri yangi qatordan"),
            'oqitish_usullari': matn_maydon(4, "Har biri yangi qatordan"),
            'tuzuvchi': matn_maydon(2), 'taqrizchi': matn_maydon(2),
            'namunaviy_dastur_asosi': matn_maydon(2), 'tasdiqlagan': matn_maydon(2),
        }

    GURUHLAR = [
        ("Pasport", ['mutaxassislik_kodi', 'mutaxassislik_nomi', 'kvalifikatsiya', 'modul_turi', 'modul_kodi',
                     'modul_nomi', 'hajmi', 'kredit', 'davomiyligi', 'prerekvizit', 'korekvizit']),
        ("Soatlar", ['nazariy_soat', 'amaliy_soat', 'laboratoriya_soat', 'ishlab_chiqarish_soat', 'mustaqil_soat']),
        ("Mazmun va usullar", ['mazmuni', 'oqitish_shakllari', 'oqitish_usullari']),
        ("Tuzuvchilar", ['tuzuvchi', 'taqrizchi', 'namunaviy_dastur_asosi', 'tasdiqlagan']),
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._tayyorla()

    def guruhlar(self):
        return [(nom, [self[f] for f in maydonlar]) for nom, maydonlar in self.GURUHLAR]


class SuperModulForm(ModulForm):
    """Super admin uchun: pasport + dasturga kira oladigan yo'nalishlar."""

    class Meta(ModulForm.Meta):
        fields = ModulForm.Meta.fields + ['yonalishlar']
        widgets = {**ModulForm.Meta.widgets, 'yonalishlar': forms.CheckboxSelectMultiple}

    GURUHLAR = [("Yo'nalishlar (kimlar o'qiydi)", ['yonalishlar']), *ModulForm.GURUHLAR]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from akademik.models import Yonalish
        self.fields['yonalishlar'].queryset = Yonalish.objects.order_by('nomi')


# --------------------------------------------------------------------------
class NatijaForm(_Asos, forms.ModelForm):
    class Meta:
        model = OqitishNatijasi
        fields = ['raqami', 'matni']
        widgets = {'matni': matn_maydon(3, "Masalan: Kompyuter tizimiga texnik xizmat ko'rsatadi ...")}
        help_texts = {'raqami': "1, 2, 3 ... — takrorlanmasin."}

    def __init__(self, *args, modul=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.modul = modul
        if not self.instance.pk:
            oxirgi = OqitishNatijasi.objects.aggregate(m=Max('raqami'))['m'] or 0
            self.fields['raqami'].initial = oxirgi + 1
        self._tayyorla()

    def clean_raqami(self):
        r = self.cleaned_data['raqami']
        qs = OqitishNatijasi.objects.filter(modul=self.modul, raqami=r).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(f"{r}-natija allaqachon mavjud.")
        return r

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.modul = self.modul
        if commit:
            obj.save()
        return obj


# --------------------------------------------------------------------------
class IndikatorForm(_Asos, forms.ModelForm):
    """Indikator + 4 ta baholash kriteriyasi bitta formada."""

    k5 = forms.CharField(label="5 — a'lo", required=False, widget=matn_maydon(2))
    k4 = forms.CharField(label="4 — yaxshi", required=False, widget=matn_maydon(2))
    k3 = forms.CharField(label="3 — qoniqarli", required=False, widget=matn_maydon(2))
    k2 = forms.CharField(label="2 — qoniqarsiz", required=False, widget=matn_maydon(2))

    class Meta:
        model = BaholashIndikatori
        fields = ['natija', 'kodi', 'matni']
        widgets = {'matni': matn_maydon(3, "Masalan: Operatsion tizimni kompyuterga o'rnatish va ishga tayyorlash")}
        help_texts = {'kodi': "Natija raqami, nuqta, tartib: 1.1, 1.2, 2.1 ..."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['natija'].queryset = OqitishNatijasi.objects.all()
        self.fields['natija'].label_from_instance = lambda n: f"{n.raqami}-natija. {n.matni[:70]}"
        self.fields['natija'].empty_label = "— natijani tanlang —"
        if self.instance.pk:
            for k in self.instance.kriteriyalar.all():
                self.fields[f'k{k.baho}'].initial = k.tavsifi
        self._tayyorla()

    def keyingi_kod(self, natija):
        """Natija uchun keyingi kod taklifi: 2.4"""
        bor = [i.kod_tartibi for i in natija.indikatorlar.all()]
        return f"{natija.raqami}.{max(bor, default=0) + 1}"

    def save(self, commit=True):
        obj = super().save(commit=commit)
        if commit:
            for baho in (5, 4, 3, 2):
                matn = (self.cleaned_data.get(f'k{baho}') or '').strip()
                if matn:
                    BaholashKriteriyasi.objects.update_or_create(indikator=obj, baho=baho, defaults={'tavsifi': matn})
                else:
                    BaholashKriteriyasi.objects.filter(indikator=obj, baho=baho).delete()
        return obj


# --------------------------------------------------------------------------
def indikator_tanlovlari():
    """Indikatorlar natijalar bo'yicha guruhlangan ro'yxat (optgroup)."""
    tanlov = [('', "— indikatorni tanlang —")]
    for n in OqitishNatijasi.objects.prefetch_related('indikatorlar'):
        tanlov.append((f"{n.raqami}-natija. {n.matni[:60]}",
                       [(i.pk, f"{i.kodi} — {i.matni[:80]}") for i in n.indikatorlar.all()]))
    return tanlov


class MavzuForm(_Asos, forms.ModelForm):
    class Meta:
        model = Mavzu
        fields = ['indikator', 'tartib', 'mashgulot_turi', 'soat', 'nomi', 'holati',
                  'maqsad', 'reja', 'bayon', 'nazorat_savollari']
        widgets = {
            'maqsad': matn_maydon(3, "Mashg'ulot yakunida talaba nimani biladi va bajara oladi"),
            'reja': matn_maydon(5, "1. Birinchi band\n2. Ikkinchi band\n3. Uchinchi band"),
            'bayon': BoyMatnWidget(),
            'nazorat_savollari': matn_maydon(6, "Har bir savol yangi qatordan"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['indikator'].choices = indikator_tanlovlari()
        self.fields['indikator'].required = True
        if not self.instance.pk:
            self.fields['tartib'].initial = (Mavzu.objects.aggregate(m=Max('tartib'))['m'] or 0) + 1
        self.fields['tartib'].help_text = "Mavzuning dasturdagi umumiy tartib raqami (takrorlanmasin)."
        self._tayyorla()


# --------------------------------------------------------------------------
class AtamaForm(_Asos, forms.ModelForm):
    class Meta:
        model = Atama
        fields = ['atama', 'inglizcha', 'tarifi', 'havola']
        widgets = {'tarifi': matn_maydon(2)}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['atama'].widget.attrs['placeholder'] = "Masalan: Protsessor"
        self.fields['inglizcha'].widget.attrs['placeholder'] = "Processor / Процессор"
        self.fields['havola'].widget.attrs['placeholder'] = "https://uz.wikipedia.org/wiki/..."
        self._tayyorla()


class MashqForm(_Asos, forms.ModelForm):
    class Meta:
        model = AmaliyMashq
        fields = ['turi', 'sarlavha', 'topshiriq', 'variantlar', 'togri_javob',
                  'bajarish_tartibi', 'kutilgan_natija', 'ball', 'fayl', 'havola', 'tartib']
        widgets = {
            'topshiriq': matn_maydon(3, "Topshiriq yoki savol matni"),
            'variantlar': matn_maydon(4, "A) ...\nB) ...\nC) ...\nD) ..."),
            'bajarish_tartibi': matn_maydon(4, "1-qadam\n2-qadam\n3-qadam"),
            'kutilgan_natija': matn_maydon(2),
        }

    def __init__(self, *args, mavzu=None, **kwargs):
        super().__init__(*args, **kwargs)
        if mavzu is not None and not self.instance.pk:
            self.fields['tartib'].initial = mavzu.mashqlar.count() + 1
        self.fields['sarlavha'].widget.attrs['placeholder'] = "Masalan: 1-amaliy mashq. Kompyuterni yig'ish"
        self.fields['havola'].widget.attrs['placeholder'] = "https://..."
        self._tayyorla()

    def clean_fayl(self):
        return MaterialForm.clean_fayl(self)


class TopshiriqYuklashForm(_Asos, forms.ModelForm):
    """Indikator bo'yicha tez topshiriq yuklash: matn, fayl yoki havoladan kamida bittasi."""
    havola = forms.URLField(label="Havola", required=False, max_length=500, assume_scheme='https',
                            validators=[URLValidator(schemes=['http', 'https'])])

    class Meta:
        model = AmaliyMashq
        fields = ['mavzu', 'sarlavha', 'topshiriq', 'fayl', 'havola']
        widgets = {'topshiriq': matn_maydon(3, "Talaba nima qilishi kerak?")}
        labels = {'topshiriq': "Topshiriq matni", 'fayl': "Fayl"}

    def __init__(self, *args, mavzular, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['mavzu'].queryset = mavzular
        self.fields['mavzu'].initial = mavzular.first()
        self.fields['topshiriq'].required = False
        self.fields['sarlavha'].widget.attrs['placeholder'] = "Masalan: 1-amaliy topshiriq"
        self._tayyorla()

    def clean_fayl(self):
        return MaterialForm.clean_fayl(self)

    def clean(self):
        d = super().clean()
        if not self.errors and not (d.get('topshiriq') or d.get('fayl') or d.get('havola')):
            raise forms.ValidationError("Topshiriq matni, fayl yoki havoladan kamida bittasini kiriting.")
        if not d.get('topshiriq'):
            d['topshiriq'] = "Topshiriq ilova qilingan fayl yoki havolada."
        return d


class HavolalarForm(_Asos, forms.Form):
    """Bir nechta URL havolani birdaniga material sifatida qo'shish."""
    havolalar = forms.CharField(label="URL havolalar", required=False, widget=matn_maydon(3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._tayyorla()

    def clean_havolalar(self):
        from django.core.exceptions import ValidationError as VE
        from django.core.validators import URLValidator
        tekshir = URLValidator(schemes=['http', 'https'])
        natija, xato = [], []
        for i, q in enumerate(self.cleaned_data['havolalar'].splitlines(), 1):
            q = q.strip()
            if not q:
                continue
            sarlavha, _, url = q.rpartition('|') if '|' in q else ('', '', q)
            url, sarlavha = url.strip(), sarlavha.strip()
            if url and not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            try:
                tekshir(url)
            except VE:
                xato.append(str(i))
                continue
            if not sarlavha:
                from urllib.parse import urlparse
                sarlavha = urlparse(url).netloc.removeprefix('www.') or url
            natija.append((sarlavha[:255], url[:500]))
        if xato:
            raise forms.ValidationError(f"{', '.join(xato)}-qatordagi havola noto'g'ri.")
        return natija


class OmmaviyAtamaForm(_Asos, forms.Form):
    matn = forms.CharField(
        label="Bir nechta atamani birdaniga qo'shish",
        widget=matn_maydon(6, "Protsessor — kompyuterning markaziy hisoblash qurilmasi\n"
                              "RAM — tezkor xotira qurilmasi\nBIOS - kompyuterning asosiy kiritish-chiqarish tizimi"),
        help_text="Har qatorda bitta: «Atama — ta'rifi» (chiziqcha, tire yoki ikki nuqta bilan ajrating).",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._tayyorla()

    def clean_matn(self):
        import re
        juftlar, xato = [], []
        for i, q in enumerate(self.cleaned_data['matn'].splitlines(), 1):
            q = q.strip()
            if not q:
                continue
            m = re.match(r'^(.+?)\s*(?:—|–|-|:)\s+(.+)$', q) or re.match(r'^(.+?)\s*(?:—|–|:)\s*(.+)$', q)
            if m:
                juftlar.append((m.group(1).strip()[:200], m.group(2).strip()))
            else:
                xato.append(str(i))
        if xato:
            raise forms.ValidationError(f"{', '.join(xato)}-qatorda ajratuvchi topilmadi (masalan: «RAM — tezkor xotira»).")
        if not juftlar:
            raise forms.ValidationError("Kamida bitta atama yozing.")
        return juftlar


class MaterialForm(_Asos, forms.ModelForm):
    class Meta:
        model = Material
        fields = ['turi', 'sarlavha', 'fayl', 'havola', 'izoh', 'tartib']
        widgets = {'izoh': matn_maydon(2)}

    def __init__(self, *args, mavzu=None, bolim=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.mavzu = mavzu
        if mavzu is not None and not self.instance.pk:
            self.fields['tartib'].initial = mavzu.materiallar.count() + 1
        self.fields['sarlavha'].widget.attrs['placeholder'] = "Masalan: 1-mavzu taqdimoti"
        self.fields['havola'].widget.attrs['placeholder'] = "https://youtube.com/..."
        nomlar = dict(Material.Turi.choices)
        if bolim is not None:
            # Faqat shu bo'limga tegishli turlar
            self.fields['turi'].choices = [(t, nomlar[t]) for t in bolim['turlar']]
            if not self.instance.pk:
                self.fields['turi'].initial = bolim['turlar'][0]
        else:
            # Turlarni talaba sahifasidagi 7 bo'lim bo'yicha guruhlab ko'rsatamiz
            self.fields['turi'].choices = [('', '— Turini tanlang —')] + [
                (f"{b['raqam']}. {b['nomi']}", [(t, nomlar[t]) for t in b['turlar']])
                for b in BOLIMLAR if b['turlar']
            ]
            self.fields['turi'].help_text = "Material talaba sahifasida tanlangan bo'limda chiqadi."
        if self.instance.pk:
            self.fields['fayl'].help_text = "Faylni almashtirmoqchi bo'lsangiz, yangisini tanlang."
        self._tayyorla()

    def clean_fayl(self):
        f = self.cleaned_data.get('fayl')
        if f and hasattr(f, 'size') and f.size > MAX_FAYL_MB * 1024 * 1024:
            raise forms.ValidationError(f"Fayl hajmi {MAX_FAYL_MB} MB dan oshmasligi kerak.")
        return f

    def clean(self):
        data = super().clean()
        if not data.get('fayl') and not data.get('havola') and not (self.instance.pk and self.instance.fayl):
            raise forms.ValidationError("Fayl yuklang yoki tashqi havola kiriting.")
        return data

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.mavzu = self.mavzu
        if commit:
            obj.save()
        return obj

    def _post_clean(self):
        # Model.clean() fayl/havola tekshiruvi uchun mavzu kerak
        if self.mavzu is not None:
            self.instance.mavzu = self.mavzu
        super()._post_clean()


# --------------------------------------------------------------------------
class ImtihonForm(_Asos, forms.ModelForm):
    class Meta:
        model = ImtihonTalabi
        fields = ['turi', 'tartib', 'matni']
        widgets = {'matni': matn_maydon(2, "Talab matni")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._tayyorla()


class AdabiyotForm(_Asos, forms.ModelForm):
    class Meta:
        model = Adabiyot
        fields = ['turi', 'tartib', 'matni', 'havola']
        widgets = {'matni': matn_maydon(2, "Muallif. Nomi. Nashriyot, yil.")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._tayyorla()


class ImportForm(_Asos, forms.Form):
    fayl = forms.FileField(label="Ishchi dastur Excel fayli (.xlsx)")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['fayl'].widget.attrs['accept'] = '.xlsx'
        self._tayyorla()

    def clean_fayl(self):
        f = self.cleaned_data['fayl']
        if not f.name.lower().endswith('.xlsx'):
            raise forms.ValidationError("Faqat .xlsx formatidagi Excel fayl qabul qilinadi.")
        if f.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Fayl hajmi 10 MB dan oshmasligi kerak.")
        return f


# --------------------------------------------------------------------------
class BahoTopshirigiForm(_Asos, forms.ModelForm):
    """Bitta baho: kriteriya matni + amaliy topshiriq (matn / fayl / havola)."""

    kriteriya = forms.CharField(label="Baholash kriteriyasi", required=False, max_length=2000, widget=matn_maydon(3))

    field_order = ['kriteriya', 'topshiriq', 'fayl', 'havola']

    class Meta:
        model = BahoTopshirigi
        fields = ['topshiriq', 'fayl', 'havola']
        widgets = {'topshiriq': matn_maydon(3)}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['havola'].widget.attrs['placeholder'] = "https://..."
        self._tayyorla()

    def clean_fayl(self):
        f = self.cleaned_data.get('fayl')
        if f and hasattr(f, 'size') and f.size > MAX_FAYL_MB * 1024 * 1024:
            raise forms.ValidationError(f"Fayl hajmi {MAX_FAYL_MB} MB dan oshmasligi kerak.")
        return f

    def clean_havola(self):
        url = self.cleaned_data.get('havola', '')
        if url and not url.lower().startswith(('http://', 'https://')):
            raise forms.ValidationError("Havola http:// yoki https:// bilan boshlanishi kerak.")
        return url

    @property
    def bosh(self):
        """Topshiriq qismi bo'shmi (fayl «tozalash» belgilangan bo'lsa ham)."""
        d = self.cleaned_data
        return not (d.get('topshiriq') or d.get('fayl') or d.get('havola'))
