"""
Ishchi o'quv dasturini Excel fayldan import qilish.

    python manage.py import_dastur data/kompyuter_tizimlari_dastur.xlsx
    python manage.py import_dastur data/kompyuter_tizimlari_dastur.xlsx --quruq   # bazaga yozmaydi

Varaqlar: Modul, Natijalar, Indikatorlar, Mavzular, Kriteriylar,
          Imtihon talablari, Adabiyotlar (1-qator — sarlavha).

Qoidalar:
  * qayta ishga tushirilganda dublikat yaratilmaydi (kod / raqam / tartib bo'yicha yangilanadi);
  * mavzularning bayoni, maqsadi, rejasi, materiallari va holatiga TEGILMAYDI;
  * hammasi bitta tranzaksiyada (transaction.atomic) bajariladi.
"""

import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from courses.dastur_excel import (
    BUTUN_MAYDONLAR, MODUL_XARITA, ROYXAT_MAYDONLARI, SOAT_MAYDONLARI,
    normallash, varaqni_topish,
)
from courses.models import (
    Adabiyot, BaholashIndikatori, BaholashKriteriyasi, ImtihonTalabi,
    Mavzu, Modul, OqitishNatijasi,
)

T = Mavzu.MashgulotTuri
URL_RE = re.compile(r'https?://[^\s<>"]+', re.IGNORECASE)


# --------------------------------------------------------------------------
# Qiymatlarni o'qish
# --------------------------------------------------------------------------
def matn(q):
    if q is None:
        return ''
    if isinstance(q, float) and q.is_integer():
        q = int(q)
    return str(q).strip()


def butun(q):
    s = matn(q).replace(',', '.')
    if not s:
        return None
    try:
        f = float(s)
    except ValueError:
        raise ValueError(f"butun son kutilgan, {q!r} berilgan")
    if not f.is_integer() or f < 0:
        raise ValueError(f"musbat butun son kutilgan, {q!r} berilgan")
    return int(f)


def onlik(q):
    s = matn(q).replace(',', '.')
    if not s:
        return None
    try:
        return Decimal(s).quantize(Decimal('0.1'))
    except InvalidOperation:
        raise ValueError(f"son kutilgan, {q!r} berilgan")


def kod(q):
    """Indikator kodi: 1.1 (Excel son qilib saqlagan bo'lsa ham) -> '1.1'."""
    if isinstance(q, float):
        s = repr(q)
    else:
        s = matn(q).replace(',', '.')
    s = s.strip().rstrip('.')
    if not re.fullmatch(r'\d+\.\d+', s):
        raise ValueError(f"indikator kodi \"1.1\" ko'rinishida bo'lishi kerak, {q!r} berilgan")
    return s


def mashgulot_turi(q):
    s = normallash(q)
    if s.startswith('naz') or s.startswith('maruza'):
        return T.NAZARIY
    if s.startswith('amal'):
        return T.AMALIY
    if s.startswith('lab'):
        return T.LABORATORIYA
    if s.startswith('ishlab'):
        return T.ISHLAB_CHIQARISH
    if s.startswith('must'):
        return T.MUSTAQIL
    raise ValueError(f"mashg'ulot turi tushunarsiz: {q!r} (nazariy / amaliy / laboratoriya / ishlab chiqarish / mustaqil)")


def baho(q):
    s = normallash(q)
    m = re.match(r'\s*([2-5])', s)
    if m:
        return int(m.group(1))
    sozlar = {'qoniqarsiz': 2, 'qoniqarli': 3, 'yaxshi': 4, 'alo': 5}
    for soz, b in sozlar.items():
        if s.startswith(soz):
            return b
    raise ValueError(f"baho 2, 3, 4 yoki 5 bo'lishi kerak, {q!r} berilgan")


def imtihon_turi(q):
    s = normallash(q)
    if s.startswith('naz'):
        return ImtihonTalabi.Turi.NAZARIY
    if s.startswith('amal'):
        return ImtihonTalabi.Turi.AMALIY
    if s.startswith('xavf'):
        return ImtihonTalabi.Turi.XAVFSIZLIK
    raise ValueError(f"imtihon talabi turi tushunarsiz: {q!r} (nazariy / amaliy / xavfsizlik)")


def adabiyot_turi(q):
    s = normallash(q)
    if s.startswith('asos'):
        return Adabiyot.Turi.ASOSIY
    if s.startswith(('internet', 'elektron', 'veb', 'web')):
        return Adabiyot.Turi.INTERNET
    raise ValueError(f"adabiyot turi tushunarsiz: {q!r} (asosiy / internet)")


def qatorlar(ws):
    """Sarlavhadan keyingi bo'sh bo'lmagan qatorlar: (excel_qator_raqami, qiymatlar)."""
    for n, qator in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if qator and any(matn(v) for v in qator):
            yield n, list(qator) + [None] * 6


def yangilash(obj, qiymatlar):
    """Maydonlarni o'rnatadi; o'zgarish bo'lsa True."""
    ozgardi = False
    for k, v in qiymatlar.items():
        maydon = obj._meta.get_field(k)
        if maydon.is_relation:                       # FK: id bo'yicha solishtiramiz
            joriy, yangi = getattr(obj, maydon.attname), (v.pk if v is not None else None)
        else:
            joriy, yangi = getattr(obj, k), v
        if joriy != yangi:
            setattr(obj, k, v)
            ozgardi = True
    return ozgardi


# --------------------------------------------------------------------------
class Command(BaseCommand):
    help = "Ishchi o'quv dasturini (modul, natijalar, indikatorlar, mavzular ...) Excel fayldan import qiladi."

    def add_arguments(self, parser):
        parser.add_argument('fayl', help="Masalan: data/kompyuter_tizimlari_dastur.xlsx")
        parser.add_argument('--quruq', action='store_true', help="Tekshirish: bazaga hech narsa yozmaydi.")

    def handle(self, *args, **opts):
        try:
            from openpyxl import load_workbook
        except ImportError:
            raise CommandError("openpyxl o'rnatilmagan: pip install -r requirements.txt")

        yol = Path(opts['fayl'])
        if not yol.exists():
            raise CommandError(f"Fayl topilmadi: {yol}")
        try:
            wb = load_workbook(yol, read_only=True, data_only=True)
        except Exception as xato:  # noqa: BLE001
            raise CommandError(f"Faylni ochib bo'lmadi: {xato}")

        self.hisob = {}          # varaq -> {'q': qo'shildi, 'y': yangilandi, 'o': o'zgarishsiz}
        self.xatolar = []
        self.ogohlantirishlar = []

        with transaction.atomic():
            modul = self.modul(varaqni_topish(wb, 'modul'))
            if modul is not None:
                self.natijalar(modul, varaqni_topish(wb, 'natija'))
                self.indikatorlar(modul, varaqni_topish(wb, 'indikator'))
                self.mavzular(varaqni_topish(wb, 'mavzu'))
                self.kriteriyalar(varaqni_topish(wb, 'kriter'))
                self.imtihon(varaqni_topish(wb, 'imtihon'))
                self.adabiyotlar(varaqni_topish(wb, 'adabiyot'))
            if opts['quruq']:
                transaction.set_rollback(True)
        wb.close()
        self.natija_chiqarish(opts['quruq'])

    # ------------------------------------------------------------------
    def _hisob(self, varaq, turi):
        h = self.hisob.setdefault(varaq, {'q': 0, 'y': 0, 'o': 0, 'd': 0})
        h[turi] += 1

    def _xato(self, varaq, n, matn_):
        self.xatolar.append(f"[{varaq}] {n}-qator: {matn_}")

    def _saqla(self, varaq, obj, yaratildi, ozgardi):
        if yaratildi:
            obj.save()
            self._hisob(varaq, 'q')
        elif ozgardi:
            obj.save()
            self._hisob(varaq, 'y')
        else:
            self._hisob(varaq, 'o')

    # ------------------------------------------------------------------
    def modul(self, ws):
        V = "Modul"
        mavjud = Modul.joriy()
        if ws is None:
            if mavjud is None:
                self.xatolar.append("[Modul] varag'i topilmadi — import to'xtatildi (avval modul kerak).")
            else:
                self.ogohlantirishlar.append("[Modul] varag'i topilmadi — mavjud modul ishlatildi.")
            return mavjud

        qiymatlar = {}
        for n, q in qatorlar(ws):
            nom, qiymat = q[0], q[1]
            maydon = MODUL_XARITA.get(normallash(nom))
            if maydon is None:
                self.ogohlantirishlar.append(f"[{V}] {n}-qator: noma'lum maydon {matn(nom)!r} — o'tkazib yuborildi.")
                continue
            try:
                if maydon in BUTUN_MAYDONLAR:
                    v = butun(qiymat)
                    if v is None and maydon in SOAT_MAYDONLARI:
                        v = 0
                elif maydon == 'kredit':
                    v = onlik(qiymat)
                elif maydon in ROYXAT_MAYDONLARI:
                    v = '\n'.join(b.strip() for b in re.split(r'[;\n]', matn(qiymat)) if b.strip())
                else:
                    v = matn(qiymat)
            except ValueError as e:
                self._xato(V, n, f"{matn(nom)}: {e}")
                continue
            qiymatlar[maydon] = v

        obj = mavjud or Modul()
        if not (qiymatlar.get('modul_nomi') or obj.modul_nomi):
            self.xatolar.append("[Modul] \"Modul nomi\" ko'rsatilmagan — import to'xtatildi.")
            return None
        ozgardi = yangilash(obj, qiymatlar)
        self._saqla(V, obj, mavjud is None, ozgardi)
        return obj

    def natijalar(self, modul, ws):
        V = "Natijalar"
        if ws is None:
            self.ogohlantirishlar.append(f"[{V}] varag'i topilmadi.")
            return
        for n, q in qatorlar(ws):
            try:
                raqami = butun(q[0])
                if not raqami:
                    raise ValueError("natija raqami bo'sh")
                matni = matn(q[1])
                if not matni:
                    raise ValueError("natija matni bo'sh")
            except ValueError as e:
                self._xato(V, n, e)
                continue
            obj = OqitishNatijasi.objects.filter(modul=modul, raqami=raqami).first()
            yangi = obj is None
            obj = obj or OqitishNatijasi(modul=modul, raqami=raqami)
            self._saqla(V, obj, yangi, yangilash(obj, {'matni': matni}))

    def indikatorlar(self, modul, ws):
        V = "Indikatorlar"
        if ws is None:
            self.ogohlantirishlar.append(f"[{V}] varag'i topilmadi.")
            return
        natijalar = {n.raqami: n for n in modul.natijalar.all()}
        for n, q in qatorlar(ws):
            try:
                kodi = kod(q[0])
                nr = butun(q[1])
                if nr is None:
                    nr = int(kodi.split('.')[0])
                natija = natijalar.get(nr)
                if natija is None:
                    raise ValueError(f"{nr}-natija topilmadi (avval «Natijalar» varag'ida bo'lsin)")
                if kodi.split('.')[0] != str(nr):
                    raise ValueError(f"kod {kodi} {nr}-natijaga mos emas")
                matni = matn(q[2])
                if not matni:
                    raise ValueError("indikator matni bo'sh")
            except ValueError as e:
                self._xato(V, n, e)
                continue
            obj = BaholashIndikatori.objects.filter(kodi=kodi).first()
            yangi = obj is None
            obj = obj or BaholashIndikatori(kodi=kodi)
            self._saqla(V, obj, yangi, yangilash(obj, {'natija': natija, 'matni': matni}))

    def mavzular(self, ws):
        V = "Mavzular"
        if ws is None:
            self.ogohlantirishlar.append(f"[{V}] varag'i topilmadi.")
            return
        indikatorlar = {i.kodi: i for i in BaholashIndikatori.objects.all()}
        korilgan = {}
        for n, q in qatorlar(ws):
            try:
                tartib = butun(q[0])
                if not tartib:
                    raise ValueError("tartib raqami bo'sh")
                if tartib in korilgan:
                    raise ValueError(f"tartib №{tartib} takrorlangan ({korilgan[tartib]}-qatorda ham bor)")
                indikator = None
                if matn(q[1]):
                    kodi = kod(q[1])
                    indikator = indikatorlar.get(kodi)
                    if indikator is None:
                        raise ValueError(f"indikator {kodi} topilmadi")
                turi = mashgulot_turi(q[2])
                nomi = matn(q[3])
                if not nomi:
                    raise ValueError("mavzu nomi bo'sh")
                soat = butun(q[4])
            except ValueError as e:
                self._xato(V, n, e)
                continue
            korilgan[tartib] = n
            obj = Mavzu.objects.filter(tartib=tartib).first()
            yangi = obj is None
            obj = obj or Mavzu(tartib=tartib)
            # Faqat dastur maydonlari — bayon, materiallar, holat va h.k. ga tegilmaydi
            qiymatlar = {'indikator': indikator, 'mashgulot_turi': turi, 'nomi': nomi}
            if soat is not None:
                qiymatlar['soat'] = soat
            self._saqla(V, obj, yangi, yangilash(obj, qiymatlar))

        ortiqcha = Mavzu.objects.exclude(tartib__in=list(korilgan)).count() if korilgan else 0
        if ortiqcha:
            self.ogohlantirishlar.append(
                f"[{V}] bazada faylda yo'q {ortiqcha} ta mavzu bor — ular o'zgartirilmadi va o'chirilmadi."
            )

    def kriteriyalar(self, ws):
        V = "Kriteriylar"
        if ws is None:
            self.ogohlantirishlar.append(f"[{V}] varag'i topilmadi.")
            return
        indikatorlar = {i.kodi: i for i in BaholashIndikatori.objects.all()}
        for n, q in qatorlar(ws):
            try:
                kodi = kod(q[0])
                indikator = indikatorlar.get(kodi)
                if indikator is None:
                    raise ValueError(f"indikator {kodi} topilmadi")
                b = baho(q[1])
                tavsifi = matn(q[2])
                if not tavsifi:
                    raise ValueError("kriteriya matni bo'sh")
            except ValueError as e:
                self._xato(V, n, e)
                continue
            obj = BaholashKriteriyasi.objects.filter(indikator=indikator, baho=b).first()
            yangi = obj is None
            obj = obj or BaholashKriteriyasi(indikator=indikator, baho=b)
            self._saqla(V, obj, yangi, yangilash(obj, {'tavsifi': tavsifi}))

    def _royxat(self, V, ws, Model, turi_fn, qoshimcha=None):
        """Imtihon talablari / adabiyotlar: (turi, tartib) bo'yicha; faylda yo'qlari o'chiriladi.

        Tartib raqami qator o'rnidan olinadi, shuning uchun bitta qator ham xato bo'lsa
        varaqqa umuman tegilmaydi (aks holda raqamlar surilib, yozuvlar o'chib ketadi).
        """
        if ws is None:
            self.ogohlantirishlar.append(f"[{V}] varag'i topilmadi.")
            return
        yozuvlar, xato_bor = [], False
        for n, q in qatorlar(ws):
            try:
                turi = turi_fn(q[0])
                matni = matn(q[1])
                if not matni:
                    raise ValueError("matn bo'sh")
            except ValueError as e:
                self._xato(V, n, e)
                xato_bor = True
                continue
            yozuvlar.append((turi, matni))
        if xato_bor:
            self.ogohlantirishlar.append(f"[{V}] xato borligi uchun bu varaq import qilinmadi.")
            return
        sanoq = {}
        saqlangan = set()
        for turi, matni in yozuvlar:
            sanoq[turi] = sanoq.get(turi, 0) + 1
            tartib = sanoq[turi]
            qiymatlar = {'matni': matni}
            if qoshimcha:
                qiymatlar.update(qoshimcha(matni))
            obj = Model.objects.filter(turi=turi, tartib=tartib).first()
            yangi = obj is None
            obj = obj or Model(turi=turi, tartib=tartib)
            self._saqla(V, obj, yangi, yangilash(obj, qiymatlar))
            saqlangan.add(obj.pk)
        if saqlangan:
            eski = Model.objects.exclude(pk__in=saqlangan)
            for _ in range(eski.count()):
                self._hisob(V, 'd')
            eski.delete()

    def imtihon(self, ws):
        self._royxat("Imtihon talablari", ws, ImtihonTalabi, imtihon_turi)

    def adabiyotlar(self, ws):
        def havola(matni):
            m = URL_RE.search(matni)
            return {'havola': m.group(0).rstrip('.,;)') if m else ''}
        self._royxat("Adabiyotlar", ws, Adabiyot, adabiyot_turi, havola)

    # ------------------------------------------------------------------
    def natija_chiqarish(self, quruq):
        w = self.stdout.write
        w('')
        w('=' * 66)
        if quruq:
            w(self.style.WARNING("QURUQ REJIM: bazaga hech narsa yozilmadi."))
        w(f"{'Varaq':<20}{'Qo`shildi':>11}{'Yangilandi':>12}{'O`zgarishsiz':>14}{'O`chirildi':>11}")
        w('-' * 66)
        jami_q = jami_y = 0
        for varaq in ("Modul", "Natijalar", "Indikatorlar", "Mavzular", "Kriteriylar",
                      "Imtihon talablari", "Adabiyotlar"):
            h = self.hisob.get(varaq, {'q': 0, 'y': 0, 'o': 0, 'd': 0})
            jami_q += h['q']
            jami_y += h['y']
            w(f"{varaq:<20}{h['q']:>11}{h['y']:>12}{h['o']:>14}{h['d']:>11}")
        w('-' * 66)
        w(self.style.SUCCESS(f"Jami qo'shildi: {jami_q}    Jami yangilandi: {jami_y}"))

        if not quruq:
            from courses.statistika import soatlar_solishtirmasi
            sol = soatlar_solishtirmasi()
            if sol:
                w('')
                w("Soatlar (mavzularda / Modul pasportida):")
                for s in sol:
                    satr = f"  {s['nomi']:<28}{s['amalda']:>4} / {s['rejada']:<4}"
                    w(self.style.SUCCESS(satr + " ✔") if s['mos'] else self.style.ERROR(satr + " ✗ mos emas"))

        for o in self.ogohlantirishlar:
            w(self.style.WARNING(f"  ! {o}"))
        if self.xatolar:
            w(self.style.ERROR(f"Xatolar: {len(self.xatolar)}"))
            for x in self.xatolar:
                w(self.style.ERROR(f"  ✗ {x}"))
        else:
            w(self.style.SUCCESS("Xatolar: 0"))
        w('=' * 66)
