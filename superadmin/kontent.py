"""
Super admin panelidagi o'quv kontenti bo'limlari (umumiy CRUD uchun ro'yxat).

Har bir bo'lim: model, forma, jadval ustunlari, qidiruv va filtrlar.
Yangi bo'lim qo'shish uchun BOLIMLAR ga bitta `Bolim(...)` yozish kifoya.
"""

from django.db.models import Q
from django.utils.html import format_html, strip_tags
from django.utils.text import Truncator

from courses.models import (
    Adabiyot, AmaliyMashq, Atama, BaholashIndikatori, ImtihonTalabi, Material, Mavzu, Modul,
    OqitishNatijasi,
)
from core.forms import BlogPostForm, OqituvchiForm
from core.models import BlogPost, Oqituvchi
from panel.forms import (
    AdabiyotForm, AtamaForm, ImtihonForm, IndikatorForm, MashqForm, MaterialForm, MavzuForm,
    NatijaForm,
)


# --------------------------------------------------------------------------
# Mavzu tanlanadigan formalar (o'qituvchi panelida mavzu URL'dan olinadi,
# bu yerda esa formaning o'zida tanlanadi)
# --------------------------------------------------------------------------
class SAMaterialForm(MaterialForm):
    class Meta(MaterialForm.Meta):
        fields = ['mavzu'] + MaterialForm.Meta.fields

    def __init__(self, *args, **kwargs):
        instance = kwargs.get('instance')
        super().__init__(*args, mavzu=getattr(instance, 'mavzu', None) if instance and instance.pk else None, **kwargs)

    def _post_clean(self):
        self.mavzu = self.cleaned_data.get('mavzu') or self.mavzu
        super()._post_clean()


class SAAtamaForm(AtamaForm):
    class Meta(AtamaForm.Meta):
        fields = ['mavzu'] + AtamaForm.Meta.fields


class SAMashqForm(MashqForm):
    class Meta(MashqForm.Meta):
        fields = ['mavzu'] + MashqForm.Meta.fields


# --------------------------------------------------------------------------
# Ustun yordamchilari
# --------------------------------------------------------------------------
def qisqa(n):
    return lambda matn: Truncator(strip_tags(matn or '')).chars(n)


def belgi(matn, tur=''):
    return format_html('<span class="sa-chip {}">{}</span>', f'sa-chip--{tur}' if tur else '', matn)


class Ustun:
    def __init__(self, sarlavha, qiymat, keng=False, sinf=''):
        self.sarlavha, self.qiymat, self.keng, self.sinf = sarlavha, qiymat, keng, sinf

    def chiqar(self, obj):
        v = self.qiymat(obj)
        return '—' if v in (None, '') else v


class Filtr:
    def __init__(self, param, nomi, tanlovlar, lookup):
        self.param, self.nomi, self._tanlovlar, self.lookup = param, nomi, tanlovlar, lookup

    @property
    def tanlovlar(self):
        t = self._tanlovlar
        return [(str(k), v) for k, v in (t() if callable(t) else t)]


class Bolim:
    def __init__(self, kalit, nomi, birlik, ikonka, model, forma, ustunlar, qidiruv,
                 filtrlar=(), tartib=None, select_related=(), forma_kwargs=None, sayt_url=None,
                 tavsif='', maydon_guruhlari=None, ruxsat='kontent', ochirish_ruxsati='kontent_ochirish',
                 guruh="O'quv dasturi"):
        self.kalit, self.nomi, self.birlik, self.ikonka = kalit, nomi, birlik, ikonka
        self.model, self.forma, self.ustunlar, self.qidiruv = model, forma, ustunlar, qidiruv
        self.filtrlar, self.tartib, self.select_related = list(filtrlar), tartib, select_related
        self.forma_kwargs = forma_kwargs or (lambda: {})
        self.sayt_url, self.tavsif = sayt_url, tavsif
        self.maydon_guruhlari = maydon_guruhlari
        # Admin ruxsatlari (superadmin/ruxsatlar.py): qo'shish/tahrirlash va o'chirish uchun
        self.ruxsat, self.ochirish_ruxsati, self.guruh = ruxsat, ochirish_ruxsati, guruh

    def tahrir_mumkin(self, user):
        from .ruxsatlar import foydalanuvchi_ruxsatlari
        return self.ruxsat in foydalanuvchi_ruxsatlari(user)

    def ochirish_mumkin(self, user):
        from .ruxsatlar import foydalanuvchi_ruxsatlari
        return self.ochirish_ruxsati in foydalanuvchi_ruxsatlari(user)

    def queryset(self):
        qs = self.model.objects.all()
        if self.select_related:
            qs = qs.select_related(*self.select_related)
        if self.tartib:
            qs = qs.order_by(*self.tartib)
        return qs

    def qidir(self, qs, q):
        shart = Q()
        for maydon in self.qidiruv:
            shart |= Q(**{f'{maydon}__icontains': q})
        return qs.filter(shart)

    def soni(self):
        return self.model.objects.count()


def _natijalar():
    return [(n.pk, f"{n.raqami}-natija") for n in OqitishNatijasi.objects.all()]


def _mavzular():
    return [(m.pk, f"{m.tartib}. {Truncator(m.nomi).chars(50)}") for m in Mavzu.objects.all()]


HOLAT_RANGI = {'tayyor': 'ok', 'qoralama': 'warn'}

BOLIMLAR = [
    Bolim(
        'natijalar', "O'qitish natijalari", "o'qitish natijasi", 'bi-bullseye', OqitishNatijasi, NatijaForm,
        ustunlar=[
            Ustun("№", lambda o: format_html('<b class="sa-num">{}</b>', o.raqami)),
            Ustun("Natija matni", lambda o: qisqa(140)(o.matni), keng=True),
            Ustun("Indikatorlar", lambda o: o.indikatorlar.count(), sinf='text-center'),
        ],
        qidiruv=['matni'], tartib=['raqami'],
        forma_kwargs=lambda: {'modul': Modul.joriy()},
        sayt_url=lambda o: f"/dastur/natija/{o.raqami}/",
        tavsif="Modul yakunida talaba erishadigan natijalar (Learning Outcomes).",
    ),
    Bolim(
        'indikatorlar', "Baholash indikatorlari", "indikator", 'bi-clipboard-data', BaholashIndikatori,
        IndikatorForm,
        ustunlar=[
            Ustun("Kod", lambda o: format_html('<b class="sa-code">{}</b>', o.kodi)),
            Ustun("Indikator", lambda o: qisqa(120)(o.matni), keng=True),
            Ustun("Natija", lambda o: f"{o.natija.raqami}-natija"),
            Ustun("Kriteriya", lambda o: f"{o.kriteriyalar.count()}/4", sinf='text-center'),
            Ustun("Mavzular", lambda o: o.mavzular.count(), sinf='text-center'),
        ],
        qidiruv=['kodi', 'matni'], select_related=['natija'],
        filtrlar=[Filtr('natija', "Natija", _natijalar, 'natija_id')],
        tavsif="Har bir indikator 2–5 ballik baholash kriteriyalari bilan.",
    ),
    Bolim(
        'mavzular', "Mavzular", "mavzu", 'bi-journal-text', Mavzu, MavzuForm,
        ustunlar=[
            Ustun("№", lambda o: format_html('<b class="sa-num">{}</b>', o.tartib)),
            Ustun("Mavzu nomi", lambda o: o.nomi, keng=True),
            Ustun("Turi", lambda o: o.get_mashgulot_turi_display()),
            Ustun("Soat", lambda o: o.soat, sinf='text-center'),
            Ustun("Indikator", lambda o: o.indikator.kodi if o.indikator else None),
            Ustun("Holati", lambda o: belgi(o.get_holati_display(), HOLAT_RANGI.get(o.holati, ''))),
        ],
        qidiruv=['nomi', 'maqsad', 'bayon'], select_related=['indikator'], tartib=['tartib'],
        filtrlar=[
            Filtr('turi', "Mashg'ulot turi", Mavzu.MashgulotTuri.choices, 'mashgulot_turi'),
            Filtr('holati', "Holati", Mavzu.Holat.choices, 'holati'),
            Filtr('natija', "Natija", _natijalar, 'indikator__natija_id'),
        ],
        sayt_url=lambda o: o.get_absolute_url(),
        tavsif="O'quv mazmuni: maqsad, reja, bayon va nazorat savollari.",
        maydon_guruhlari=[
            ("Asosiy", 'bi-info-circle', ['indikator', 'tartib', 'mashgulot_turi', 'soat', 'nomi', 'holati']),
            ("Mazmun", 'bi-text-paragraph', ['maqsad', 'reja', 'bayon']),
            ("Nazorat", 'bi-patch-question', ['nazorat_savollari']),
        ],
    ),
    Bolim(
        'materiallar', "Materiallar", "material", 'bi-folder2-open', Material, SAMaterialForm,
        ustunlar=[
            Ustun("Sarlavha", lambda o: o.sarlavha, keng=True),
            Ustun("Turi", lambda o: belgi(o.get_turi_display())),
            Ustun("Mavzu", lambda o: f"{o.mavzu.tartib}-mavzu"),
            Ustun("Fayl / havola", lambda o: (format_html('<span class="sa-code">{}</span> {}', o.kengaytma.upper(), o.hajm_matn)
                                             if o.fayl else (format_html('<i class="bi bi-link-45deg"></i> havola') if o.havola else None))),
        ],
        qidiruv=['sarlavha', 'izoh', 'havola'], select_related=['mavzu'],
        tartib=['mavzu__tartib', 'tartib', 'id'],
        filtrlar=[
            Filtr('turi', "Turi", Material.Turi.choices, 'turi'),
            Filtr('mavzu', "Mavzu", _mavzular, 'mavzu_id'),
        ],
        sayt_url=lambda o: o.fayl.url if o.fayl else o.havola,
        tavsif="Taqdimot, video, rasm, texnologik xarita va boshqa fayllar.",
    ),
    Bolim(
        'glossariy', "Glossariy", "atama", 'bi-book', Atama, SAAtamaForm,
        ustunlar=[
            Ustun("Atama", lambda o: format_html('<b>{}</b>', o.atama)),
            Ustun("Ta'rifi", lambda o: qisqa(110)(o.tarifi), keng=True),
            Ustun("Inglizcha", lambda o: o.inglizcha),
            Ustun("Mavzu", lambda o: f"{o.mavzu.tartib}-mavzu"),
        ],
        qidiruv=['atama', 'tarifi', 'inglizcha'], select_related=['mavzu'],
        filtrlar=[Filtr('mavzu', "Mavzu", _mavzular, 'mavzu_id')],
        tavsif="Atamalar lug'ati — har bir atama mavzuga bog'langan.",
    ),
    Bolim(
        'mashqlar', "Mashq va testlar", "mashq / test", 'bi-ui-checks', AmaliyMashq, SAMashqForm,
        ustunlar=[
            Ustun("Sarlavha", lambda o: o.sarlavha, keng=True),
            Ustun("Turi", lambda o: belgi(o.get_turi_display(), 'info' if o.turi == 'test' else '')),
            Ustun("Mavzu", lambda o: f"{o.mavzu.tartib}-mavzu"),
            Ustun("Ball", lambda o: o.ball, sinf='text-center'),
        ],
        qidiruv=['sarlavha', 'topshiriq'], select_related=['mavzu'],
        filtrlar=[
            Filtr('turi', "Turi", AmaliyMashq.Turi.choices, 'turi'),
            Filtr('mavzu', "Mavzu", _mavzular, 'mavzu_id'),
        ],
        tavsif="Amaliy mashqlar, mustaqil topshiriqlar va test savollari.",
    ),
    Bolim(
        'imtihon', "Imtihon talablari", "imtihon talabi", 'bi-mortarboard', ImtihonTalabi, ImtihonForm,
        ustunlar=[
            Ustun("№", lambda o: format_html('<b class="sa-num">{}</b>', o.tartib)),
            Ustun("Talab", lambda o: qisqa(150)(o.matni), keng=True),
            Ustun("Turi", lambda o: belgi(o.get_turi_display())),
        ],
        qidiruv=['matni'],
        filtrlar=[Filtr('turi', "Turi", ImtihonTalabi.Turi.choices, 'turi')],
    ),
    Bolim(
        'adabiyotlar', "Adabiyotlar", "adabiyot", 'bi-bookshelf', Adabiyot, AdabiyotForm,
        ustunlar=[
            Ustun("№", lambda o: format_html('<b class="sa-num">{}</b>', o.tartib)),
            Ustun("Manba", lambda o: qisqa(150)(o.matni), keng=True),
            Ustun("Turi", lambda o: belgi(o.get_turi_display())),
        ],
        qidiruv=['matni', 'havola'],
        filtrlar=[Filtr('turi', "Turi", Adabiyot.Turi.choices, 'turi')],
    ),
    Bolim(
        'blog', "Blog", "blog post", 'bi-newspaper', BlogPost, BlogPostForm,
        ustunlar=[
            Ustun("Sarlavha", lambda o: o.sarlavha, keng=True),
            Ustun("Holati", lambda o: belgi("Chop etilgan", 'ok') if o.korinadimi
                  else belgi("Rejalashtirilgan" if o.holati == 'chop' else "Qoralama", 'warn')),
            Ustun("Sana", lambda o: o.chop_sanasi.strftime('%d.%m.%Y %H:%M') if o.chop_sanasi else None),
            Ustun("Muallif", lambda o: o.muallif_nomi),
        ],
        qidiruv=['sarlavha', 'qisqacha', 'matn'], select_related=['muallif'],
        filtrlar=[Filtr('holati', "Holati", BlogPost.Holat.choices, 'holati')],
        sayt_url=lambda o: o.get_absolute_url(),
        tavsif="Yangiliklar va maqolalar — bosh sahifadagi «Blog» bo'limida ko'rinadi.",
        maydon_guruhlari=[
            ("Asosiy", 'bi-info-circle', ['sarlavha', 'qisqacha', 'rasm', 'holati', 'chop_sanasi', 'slug']),
            ("Matn", 'bi-text-paragraph', ['matn']),
        ],
        ruxsat='blog', ochirish_ruxsati='blog', guruh="Sayt",
    ),
    Bolim(
        'oqituvchilar', "O'qituvchilar (bosh sahifa)", "o'qituvchi", 'bi-person-badge', Oqituvchi, OqituvchiForm,
        ustunlar=[
            Ustun("Rasm", lambda o: format_html('<img class="sa-thumb" src="{}" alt="" width="40" height="40">', o.rasm.url)
                  if o.rasm else format_html('<span class="sa-avatar sa-avatar--sm">{}</span>', o.bosh_harflar)),
            Ustun("F.I.Sh.", lambda o: o.fish, keng=True),
            Ustun("Lavozimi", lambda o: o.lavozim),
            Ustun("Tartib", lambda o: format_html('<b class="sa-num">{}</b>', o.tartib)),
            Ustun("Holati", lambda o: belgi("Ko'rinadi", 'ok') if o.faol else belgi("Yashirin", 'warn')),
        ],
        qidiruv=['fish', 'lavozim', 'fan'],
        filtrlar=[Filtr('faol', "Holati", [('1', "Ko'rinadi"), ('0', "Yashirin")], 'faol')],
        sayt_url=lambda o: '/#oqituvchilar',
        tavsif="Bosh sahifadagi «Pedagoglar jamoasi» slayd-shousi: rasm, F.I.Sh. va lavozim.",
        maydon_guruhlari=[
            ("Asosiy", 'bi-person-badge', ['fish', 'lavozim', 'rasm']),
            ("Qo'shimcha", 'bi-sliders', ['fan', 'tajriba', 'tartib', 'faol']),
        ],
        ruxsat='oqituvchilar', ochirish_ruxsati='oqituvchilar', guruh="Sayt",
    ),
]

BOLIM = {b.kalit: b for b in BOLIMLAR}
