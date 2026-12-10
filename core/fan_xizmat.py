"""
Fanlar uchun yagona ma'lumot qatlami.

Saytda ikki xil fan bor:
  * «modul ulangan» fan (Kompyuter tizimlari) — ma'lumoti relatsion jadvallarda (Modul, OqitishNatijasi, Mavzu...);
  * qolgan fanlar — ma'lumoti KasbFani.panel (JSON) maydonida.

Barcha view va shablonlar shu modul qaytargan BIR XIL tuzilma (`FanMalumot`) bilan ishlaydi, shuning uchun
fan sahifasi, natija sahifasi, mavzu sahifasi va bosh sahifadagi fan oynasi hammasi bitta shablondan chiqadi.
Bu modul bazaga hech narsa yozmaydi.
"""

import re
from collections import OrderedDict
from dataclasses import dataclass, field
from urllib.parse import urlparse

from django.urls import reverse
from django.utils.text import slugify

from courses.statistika import tayyorlik_hisoboti, yuklama_segmentlari
from .models import KasbFani

# Soat turlari: (kalit, nomi, rangi). Ranglar courses.statistika.YUKLAMA_TURLARI bilan bir xil.
TUR_NOMI = {
    'nazariy': "Nazariy",
    'amaliy': "Amaliy",
    'laboratoriya': "Laboratoriya",
    'ishlab_chiqarish': "Ishlab chiqarish amaliyoti",
    'mustaqil': "Mustaqil ta'lim",
}
TUR_RANGI = {
    'nazariy': '#2F5D8C', 'amaliy': '#3E8063', 'laboratoriya': '#6C7A96',
    'ishlab_chiqarish': '#9E3B47', 'mustaqil': '#C29A45',
}
# JSON paneldagi mavzu nomi «Nazariy: ...» ko'rinishida boshlanadi
PREFIKS_TURI = {
    'nazariy': 'nazariy', 'amaliy': 'amaliy', 'laboratoriya': 'laboratoriya',
    'ishlab chiqarish amaliyoti': 'ishlab_chiqarish', "mustaqil ta'lim": 'mustaqil',
}
# Panel `soat` lug'atidagi kalitlar
PANEL_SOAT_KALITI = {'nazariy': 'nazariy', 'amaliy': 'amaliy', 'ishlab': 'ishlab_chiqarish', 'mustaqil': 'mustaqil'}


_APOSTROF = str.maketrans({'’': "'", '‘': "'", 'ʼ': "'", 'ʻ': "'", '`': "'", '´': "'"})


def apostrof(matn):
    """Turli apostroflarni (’ ‘ ʼ ʻ ` ´) saytdagi yagona «'» ga keltiradi. Faqat ko'rsatish uchun, bazaga yozilmaydi."""
    return str(matn or '').translate(_APOSTROF)


def _int(x):
    try:
        return max(int(x), 0)
    except (TypeError, ValueError):
        return 0


@dataclass
class MavzuM:
    tartib: int
    nomi: str
    soat: int
    turi: str
    holat: str = 'qoralama'
    url: str = ''
    materiallar_soni: int = 0
    natija_raqami: int | None = None
    indikator_kodi: str = ''
    kalit: str = ''                  # o'zgarmas kalit: modulli fanda pk, qolganida panel JSON "id"

    @property
    def turi_nomi(self):
        return TUR_NOMI.get(self.turi, '')

    @property
    def tayyor(self):
        return self.holat == 'tayyor'


@dataclass
class IndikatorM:
    kodi: str
    matni: str
    ball: int | None = None
    mavzular: list = field(default_factory=list)
    kriteriyalar: list = field(default_factory=list)    # [(baho_nomi, baho_kodi, tavsif)]
    kalit: str = ''                  # o'zgarmas kalit: modulli fanda pk, qolganida panel JSON "id"
    jadval: dict = field(default_factory=dict)           # baholash jadvali (core/baholash.py)

    @property
    def soat(self):
        return sum(m.soat for m in self.mavzular)

    @property
    def guruhlar(self):
        return guruhlash(self.mavzular)


@dataclass
class NatijaM:
    raqami: int
    matni: str
    tavsif: str = ''
    indikatorlar: list = field(default_factory=list)
    mavzular: list = field(default_factory=list)         # natijaga tegishli BARCHA mavzular

    @property
    def guruhlar(self):
        return guruhlash(self.mavzular)

    @property
    def soatlar(self):
        return soatlar_hisobi(self.mavzular)


@dataclass
class FanMalumot:
    pk: int
    slug: str
    nom: str
    soat: int                       # bosh sahifa kartasidagi soat (auditoriya: nazariy + amaliy + ...)
    modul: bool
    tavsif: str = ''
    pasport: dict = field(default_factory=dict)
    natijalar: list = field(default_factory=list)
    mavzular: list = field(default_factory=list)         # fandagi barcha mavzular (tartib bo'yicha)
    resurslar: list = field(default_factory=list)        # [(nomi, url)]
    reja_soat: dict = field(default_factory=dict)        # o'quv rejadagi soatlar {tur: soat}
    video_soni: int = 0
    test_soni: int = 0
    atama_soni: int = 0
    toliqlik_foizi: int = 0         # materiallar to'liqligi (faqat modulli fanda hisoblanadi)

    # ---- tuzilma ----
    @property
    def url(self):
        return reverse('core:fan', args=[self.slug])

    def natija_url(self, raqami):
        return reverse('core:fan_natija', args=[self.slug, raqami])

    def natija(self, raqami):
        return next((n for n in self.natijalar if n.raqami == raqami), None)

    # ---- hisoblar (faqat ma'lumotdan) ----
    @property
    def mavzu_soni(self):
        return len(self.mavzular)

    @property
    def natija_soni(self):
        return len(self.natijalar)

    @property
    def indikator_soni(self):
        return sum(len(n.indikatorlar) for n in self.natijalar)

    @property
    def tayyor_soni(self):
        return sum(1 for m in self.mavzular if m.tayyor)

    @property
    def qoralama_soni(self):
        return self.mavzu_soni - self.tayyor_soni

    @property
    def tayyor_foiz(self):
        return round(self.tayyor_soni * 100 / self.mavzu_soni) if self.mavzu_soni else 0

    @property
    def mavzu_soatlari(self):
        return soatlar_hisobi(self.mavzular)

    @property
    def guruhlar(self):
        return guruhlash(self.mavzular)

    @property
    def bosh(self):
        """Ko'rsatadigan ma'lumoti bormi (bo'lmasa «hozircha qo'shilmagan» holati chiqadi)."""
        return bool(self.natijalar or self.mavzular or self.tavsif or self.resurslar or self.reja_soat)

    @property
    def yuklama(self):
        """O'quv rejadagi soatlar bo'yicha donut diagramma; reja bo'lmasa — mavzular soatlaridan."""
        manba = self.reja_soat or {k: v for k, v in self.mavzu_soatlari.items() if k in TUR_NOMI}
        return yuklama_segmentlari(
            {'nomi': TUR_NOMI[k], 'rang': TUR_RANGI[k], 'soat': manba.get(k, 0)} for k in TUR_NOMI
        )

    @property
    def auditoriya_soat(self):
        r = self.reja_soat
        return sum(r.get(k, 0) for k in TUR_NOMI if k != 'mustaqil')

    @property
    def mustaqil_soat(self):
        return self.reja_soat.get('mustaqil', 0)

    @property
    def jami_soat(self):
        return self.auditoriya_soat + self.mustaqil_soat

    @property
    def ogohlantirishlar(self):
        """
        Reja bilan mavzular orasidagi farqlar (faqat ogohlantirish — ma'lumot o'zgartirilmaydi).
        """
        chiqish = []
        if self.reja_soat and self.auditoriya_soat != self.soat:
            chiqish.append(
                f"Karta soati ({self.soat}) o'quv rejadagi auditoriya soatlariga ({self.auditoriya_soat}) mos emas."
            )
        mavzu = self.mavzu_soatlari
        if self.reja_soat and self.mavzular:
            for k, nomi in TUR_NOMI.items():
                reja, amalda = self.reja_soat.get(k, 0), mavzu.get(k, 0)
                if reja != amalda and (reja or amalda):
                    chiqish.append(f"{nomi}: rejada {reja} soat, mavzularda {amalda} soat.")
        return chiqish


# ---------------------------------------------------------------------------
# Umumiy yordamchilar
# ---------------------------------------------------------------------------
def soatlar_hisobi(mavzular):
    """{'nazariy': n, 'amaliy': n, ..., 'auditoriya': n, 'mustaqil': n, 'jami': n}"""
    s = {k: 0 for k in TUR_NOMI}
    for m in mavzular:
        s[m.turi] = s.get(m.turi, 0) + m.soat
    s['auditoriya'] = sum(v for k, v in s.items() if k in TUR_NOMI and k != 'mustaqil')
    s['jami'] = s['auditoriya'] + s['mustaqil']
    # natija sahifasi uchun: laboratoriya va ishlab chiqarish — amaliyga qo'shiladi
    s['amaliy_jami'] = s['amaliy'] + s['laboratoriya'] + s['ishlab_chiqarish']
    return s


def guruhlash(mavzular):
    """Mavzular ikki guruhga: auditoriya (nazariy+amaliy) va mustaqil ta'lim. Bo'sh guruh qaytarilmaydi."""
    aud = [m for m in mavzular if m.turi != 'mustaqil']
    must = [m for m in mavzular if m.turi == 'mustaqil']
    chiqish = []
    if aud:
        s = soatlar_hisobi(aud)
        chiqish.append({'turi': 'auditoriya', 'sarlavha': "Nazariy va amaliy mashg'ulotlar",
                        'ikonka': 'bi-journal-bookmark', 'mavzular': aud, 'soat': s['auditoriya'],
                        'nazariy': s['nazariy'], 'amaliy': s['amaliy_jami']})
    if must:
        chiqish.append({'turi': 'mustaqil', 'sarlavha': "Mustaqil ta'lim", 'ikonka': 'bi-person-workspace',
                        'mavzular': must, 'soat': sum(m.soat for m in must)})
    return chiqish


# Ba'zi fanlarda indikator matni o'zi «AC1.1 ...» kodi bilan boshlanadi — kod alohida belgi sifatida chiqadi
_AC_PREFIKS = re.compile(r'^\s*AC\s*\d+(?:\.\d+)?\s*[:.\-–]?\s*', re.IGNORECASE)


def _asoslar(matn):
    """Matndagi so'zlarning birinchi 5 harfi (qo'shimchalar farqini yo'qotish uchun): {'kompy', 'qurilm', ...}"""
    return {w[:5] for w in re.findall(r"[a-zA-ZЀ-ӿ]{4,}", apostrof(matn).lower().replace("'", ''))}


def _mavzularni_indikatorga_biriktir(natija):
    """
    JSON fanlarda mavzu indikatorga emas, faqat natijaga bog'langan. Sahifa «Kompyuter tizimlari» kabi
    ko'rinishi uchun mavzular indikator matniga mazmunan yaqinligi bo'yicha biriktiriladi
    (umumiy so'z asoslari soni; teng yoki 0 bo'lsa — oldingi mavzu qaysi indikatorda bo'lsa, o'sha).
    Bu TAXMINIY taqsimot: bazadagi ma'lumot o'zgartirilmaydi.
    """
    if not natija.indikatorlar:
        return
    asoslar = [_asoslar(i.matni) for i in natija.indikatorlar]
    oldingi = 0
    for m in natija.mavzular:
        ball = [len(_asoslar(m.nomi) & a) for a in asoslar]
        eng = max(ball)
        if eng == 0:
            tanlangan = oldingi
        else:
            nomzodlar = [i for i, b in enumerate(ball) if b == eng]
            tanlangan = oldingi if oldingi in nomzodlar else nomzodlar[0]
        natija.indikatorlar[tanlangan].mavzular.append(m)
        m.indikator_kodi = natija.indikatorlar[tanlangan].kodi
        oldingi = tanlangan


def _xavfsiz_url(url):
    url = str(url or '').strip()
    return url if urlparse(url).scheme.lower() in ('http', 'https') else ''


# ---------------------------------------------------------------------------
# Slug: bazada saqlanmaydi (migratsiya kerak emas) — fan nomidan yasaladi
# ---------------------------------------------------------------------------
def fan_slug_xaritasi():
    """{slug: KasbFani} — nomlari bir xil bo'lsa, keyingisiga pk qo'shiladi."""
    xarita = OrderedDict()
    for f in KasbFani.objects.all():
        asos = slugify(f.nom) or f'fan-{f.pk}'
        slug = asos if asos not in xarita else f'{asos}-{f.pk}'
        xarita[slug] = f
    return xarita


def fan_slugi(fan):
    for slug, f in fan_slug_xaritasi().items():
        if f.pk == fan.pk:
            return slug
    return slugify(fan.nom) or f'fan-{fan.pk}'


def fan_topish(slug):
    """KasbFani yoki None. Faol bo'lmagan fan ommaga ko'rinmaydi (chaqiruvchi tekshiradi)."""
    return fan_slug_xaritasi().get(slug)


def modul_fani():
    """To'liq modul ulangan fan (eski /dastur/... havolalari shunga yo'naltiriladi)."""
    return KasbFani.objects.filter(modul_ulangan=True).order_by('tartib', 'id').first()


# ---------------------------------------------------------------------------
# Qurish
# ---------------------------------------------------------------------------
def _panel_kriteriyalari(xom):
    """Panel JSON dagi {"5": matn, ...} → [(baho_nomi, baho, matn)], yuqori bahodan boshlab."""
    from courses.models import BaholashKriteriyasi
    if not isinstance(xom, dict):
        return []
    return [(b.label, b.value, apostrof(xom[str(b.value)]).strip())
            for b in sorted(BaholashKriteriyasi.Baho, reverse=True) if xom.get(str(b.value))]


def _panel_fan(fan, slug):
    p = fan.panel if isinstance(fan.panel, dict) else {}
    reja = {}
    for kalit, tur in PANEL_SOAT_KALITI.items():
        v = _int((p.get('soat') or {}).get(kalit))
        if v:
            reja[tur] = v

    natijalar, id_xarita = [], {}
    xom_natijalar = [n for n in (p.get('natijalar') or []) if isinstance(n, dict)]
    if xom_natijalar:
        for i, n in enumerate(xom_natijalar, 1):
            raqami = _int(n.get('raqam')) or i
            nat = NatijaM(raqami=raqami, matni=apostrof(n.get('nom')).strip(), tavsif=apostrof(n.get('tavsif')))
            natijalar.append(nat)
            id_xarita[n.get('id')] = nat
    else:   # eski usul: matn maydoni (har qatori — bitta natija)
        for i, q in enumerate(fan.natijalar_royxati, 1):
            natijalar.append(NatijaM(raqami=i, matni=apostrof(q)))

    # indikatorlar: kodi «<natija>.<n>» ko'rinishida avtomatik beriladi
    sanoq = {}
    for ind in p.get('indikatorlar') or []:
        if not isinstance(ind, dict):
            continue
        nat = id_xarita.get(ind.get('natija'))
        if nat is None:
            continue
        sanoq[nat.raqami] = sanoq.get(nat.raqami, 0) + 1
        kodi = f"{nat.raqami}.{sanoq[nat.raqami]}"
        nat.indikatorlar.append(IndikatorM(
            kalit=str(ind.get('id') or kodi), kodi=kodi, matni=_AC_PREFIKS.sub('', apostrof(ind.get('matn'))).strip(),
            ball=_int(ind.get('ball')) or None,
            kriteriyalar=_panel_kriteriyalari(ind.get('kriteriyalar')),
        ))

    mavzular = []
    xom_mavzular = [m for m in (p.get('mavzular') or []) if isinstance(m, dict)]
    if not xom_mavzular:
        xom_mavzular = [{'nom': q} for q in fan.mavzular_royxati]
    for i, m in enumerate(xom_mavzular, 1):
        nom = apostrof(m.get('nom')).strip()
        turi = 'nazariy'
        bosh, ajratgich, qolgan = nom.partition(':')
        if ajratgich and bosh.strip().lower() in PREFIKS_TURI:
            turi, nom = PREFIKS_TURI[bosh.strip().lower()], qolgan.strip()
        nat = id_xarita.get(m.get('natija'))
        mv = MavzuM(
            kalit=str(m.get('id') or f't{i}'), tartib=i, nomi=nom, soat=_int(m.get('soat')), turi=turi, holat=str(m.get('holat') or 'qoralama'),
            url=reverse('core:fan_mavzu', args=[slug, i]), natija_raqami=nat.raqami if nat else None,
        )
        mavzular.append(mv)
        if nat:
            nat.mavzular.append(mv)

    for nat in natijalar:
        _mavzularni_indikatorga_biriktir(nat)

    resurslar = []
    for r in p.get('resurslar') or []:
        if isinstance(r, dict) and _xavfsiz_url(r.get('url')):
            resurslar.append((str(r.get('nom') or r['url']).strip(), r['url'].strip()))
    resurslar += fan.havolalar_royxati
    korilgan, noyob = set(), []
    for nom, url in resurslar:          # panel va matn maydonida bir xil havola ikki marta bo'lmasin
        if url.rstrip('/').lower() not in korilgan:
            korilgan.add(url.rstrip('/').lower())
            noyob.append((nom, url))
    resurslar = noyob

    return FanMalumot(
        pk=fan.pk, slug=slug, nom=fan.nom, soat=fan.soat, modul=False, tavsif=fan.tavsif,
        pasport=p.get('pasport') if isinstance(p.get('pasport'), dict) else {},
        natijalar=natijalar, mavzular=mavzular, resurslar=resurslar, reja_soat=reja,
        video_soni=sum(1 for r in p.get('resurslar') or [] if isinstance(r, dict) and r.get('tur') == 'video'),
    )


def _modul_fan(fan, slug):
    from courses.models import AmaliyMashq, Atama, BaholashKriteriyasi, Material, Mavzu, Modul, OqitishNatijasi
    from django.db.models import Prefetch

    T = Mavzu.MashgulotTuri
    tur_xaritasi = {T.NAZARIY: 'nazariy', T.AMALIY: 'amaliy', T.LABORATORIYA: 'laboratoriya',
                    T.ISHLAB_CHIQARISH: 'ishlab_chiqarish', T.MUSTAQIL: 'mustaqil'}
    modul = Modul.joriy()
    qs = OqitishNatijasi.objects.prefetch_related(
        Prefetch('indikatorlar__mavzular', queryset=Mavzu.objects.order_by('tartib').prefetch_related('materiallar')),
        Prefetch('indikatorlar__kriteriyalar', queryset=BaholashKriteriyasi.objects.order_by('-baho')),
    ).order_by('raqami')

    natijalar, mavzular, korilgan = [], [], {}
    for n in qs:
        nat = NatijaM(raqami=n.raqami, matni=apostrof(n.matni))
        for ind in n.indikatorlar.all():
            im = IndikatorM(kalit=str(ind.pk), kodi=ind.kodi, matni=apostrof(ind.matni), kriteriyalar=[
                (k.get_baho_display(), k.baho, k.tavsifi) for k in ind.kriteriyalar.all()])
            for m in ind.mavzular.all():
                mv = MavzuM(
                    kalit=str(m.pk), tartib=m.tartib, nomi=apostrof(m.nomi), soat=m.soat, turi=tur_xaritasi.get(m.mashgulot_turi, 'nazariy'),
                    holat='tayyor' if m.holati == Mavzu.Holat.TAYYOR else 'qoralama', url=m.get_absolute_url(),
                    materiallar_soni=len(m.materiallar.all()), natija_raqami=n.raqami, indikator_kodi=ind.kodi,
                )
                im.mavzular.append(mv)
                nat.mavzular.append(mv)
                if m.pk not in korilgan:
                    korilgan[m.pk] = mv
                    mavzular.append(mv)
            nat.indikatorlar.append(im)
        natijalar.append(nat)
    mavzular.sort(key=lambda m: m.tartib)

    reja = {}
    if modul:
        reja = {k: v for k, v in {
            'nazariy': modul.nazariy_soat, 'amaliy': modul.amaliy_soat, 'laboratoriya': modul.laboratoriya_soat,
            'ishlab_chiqarish': modul.ishlab_chiqarish_soat, 'mustaqil': modul.mustaqil_soat}.items() if v}
    return FanMalumot(
        pk=fan.pk, slug=slug, nom=fan.nom, soat=fan.soat, modul=True, tavsif=fan.tavsif,
        natijalar=natijalar, mavzular=mavzular, reja_soat=reja,
        video_soni=Material.objects.filter(turi=Material.Turi.VIDEO).count(),
        test_soni=AmaliyMashq.objects.filter(turi='test').count(),
        atama_soni=Atama.objects.count(),
        toliqlik_foizi=tayyorlik_hisoboti()['umumiy_toliqlik'],
    )


def fan_malumoti(fan, slug=None):
    """KasbFani -> FanMalumot (modul ulangan bo'lsa relatsion jadvallardan, aks holda panel JSON'dan)."""
    slug = slug or fan_slugi(fan)
    return _modul_fan(fan, slug) if fan.modul_ulangan else _panel_fan(fan, slug)


def barcha_fanlar(faqat_faol=True):
    """[FanMalumot] — tartib bo'yicha; slug'lar bir marta hisoblanadi."""
    chiqish = []
    for slug, f in fan_slug_xaritasi().items():
        if faqat_faol and not f.faol:
            continue
        chiqish.append(fan_malumoti(f, slug))
    return chiqish


def pasport_qatorlari(fm, sayt, modul):
    """
    Fan pasporti: [{'nomi', 'qiymat'}]. Qiymatlar faqat bazadan; «Modul» qatorida har doim FAN nomi
    (Modul.modul_nomi eski ma'lumotda mutaxassislik nomi bo'lib qolgan bo'lishi mumkin).
    """
    def q(nomi, qiymat, majburiy=True):
        return {'nomi': nomi, 'qiymat': qiymat or '—'} if qiymat or majburiy else None

    turi = ''
    if fm.modul:
        turi = (modul.modul_turi if modul else '') or sayt.get_fan_turi_display()
    else:
        turi = fm.pasport.get('bosqich', '')
    if fm.reja_soat:
        hajm = (f"{fm.jami_soat} akademik soat" +
                (f" (auditoriya {fm.auditoriya_soat} + mustaqil ta'lim {fm.mustaqil_soat})" if fm.mustaqil_soat else ''))
    else:
        hajm = f"{fm.soat} akademik soat"
    if fm.modul and modul and modul.kredit is not None:
        hajm += f" / {modul.kredit.normalize():f} kredit"
    qatorlar = [
        q("Kasb / mutaxassislik", sayt.mutaxassislik),
        q("Kvalifikatsiya", sayt.kvalifikatsiya),
        q("Fan / modul", fm.nom),
        q("Modul turi", turi),
        q("Modul hajmi", hajm),
        q("Prerekvizit", modul.prerekvizit if (fm.modul and modul) else '', majburiy=False),
        q("O'quv yili", sayt.oquv_yili),
    ]
    return [x for x in qatorlar if x]


def mavzu_bolimlari(fm, indikator=None):
    """
    Mavzu sahifasining 7 ta bo'limi (courses.bolimlar.BOLIMLAR bilan bir xil) + har bir bo'limda nechta element borligi.
    JSON fanlarda bo'lim materiallari (video, bayon, atamalar) hali bazada yo'q — soni faqat haqiqiy ma'lumotdan:
    «Mavzular to'plami» — fan bo'yicha havolalar, «Baholash vositalari» — indikatorning baholash kriteriyalari yoki balli.
    """
    from courses.bolimlar import BOLIMLAR
    soni = {'mavzular-toplami': len(fm.resurslar), 'baholash': 1 if (indikator and (indikator.kriteriyalar or indikator.ball)) else 0}
    return [{**b, 'soni': soni.get(b['slug'], 0)} for b in BOLIMLAR]
