"""
Excel fayldan mavzularni import qilish.

    python manage.py import_mavzular mavzular.xlsx
    python manage.py import_mavzular mavzular.xlsx --quruq      # bazaga yozmasdan tekshirish
    python manage.py import_mavzular mavzular.xlsx --varaq Mavzular

Ustunlar: № | Mavzu nomi | Mashg'ulot turi | Soat | Bo'lim (ixtiyoriy)
Mavzu tartib raqami (№) bo'yicha topiladi: mavjud bo'lsa yangilanadi, bo'lmasa qo'shiladi.
"""

import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max

from courses.models import Bolim, Mavzu
from courses.utils import APOSTROFLAR

T = Mavzu.MashgulotTuri


def normallash(qiymat):
    """Solishtirish uchun: kichik harf, apostroflarsiz, ortiqcha bo'shliqsiz."""
    s = str(qiymat or '').strip().lower()
    for belgi in APOSTROFLAR:
        s = s.replace(belgi, '')
    return re.sub(r'\s+', ' ', s)


def mashgulot_turini_aniqlash(qiymat):
    s = normallash(qiymat)
    if not s:
        return T.NAZARIY
    if s.startswith('oquv') or 'amaliyot' in s:      # "o'quv amaliyoti"
        return T.OQUV_AMALIYOTI
    if s.startswith('lab'):
        return T.LABORATORIYA
    if s.startswith('amal'):
        return T.AMALIY
    if s.startswith(('naz', 'maruza', 'lek')):
        return T.NAZARIY
    return None


def butun_son(qiymat):
    if qiymat is None or str(qiymat).strip() == '':
        return None
    try:
        son = float(str(qiymat).replace(',', '.').strip())
    except ValueError:
        return None
    if son != int(son) or son < 0:
        return None
    return int(son)


def ustunlarni_aniqlash(sarlavha):
    """Sarlavha qatoridan ustun indekslarini topish."""
    xarita = {}
    for i, katak in enumerate(sarlavha):
        s = normallash(katak)
        if not s:
            continue
        if 'tartib' not in xarita and (s in ('№', 'no', 'n', 't/r', 'tr', '#') or s.startswith(('№', 'tartib'))):
            xarita['tartib'] = i
        elif 'nomi' not in xarita and 'mavzu' in s:
            xarita['nomi'] = i
        elif 'turi' not in xarita and ('mashgulot' in s or 'turi' in s):
            xarita['turi'] = i
        elif 'soat' not in xarita and 'soat' in s:
            xarita['soat'] = i
        elif 'bolim' not in xarita and 'bolim' in s:
            xarita['bolim'] = i
    return xarita


class Command(BaseCommand):
    help = "Excel (.xlsx) fayldan mavzularni import qiladi: № | Mavzu nomi | Mashg'ulot turi | Soat | Bo'lim"

    def add_arguments(self, parser):
        parser.add_argument('fayl', help="Excel fayl yo'li, masalan: mavzular.xlsx")
        parser.add_argument('--varaq', help="Varaq (sheet) nomi. Ko'rsatilmasa — birinchi varaq.")
        parser.add_argument(
            '--quruq', action='store_true',
            help="Faqat tekshirish: natijani ko'rsatadi, lekin bazaga yozmaydi.",
        )

    def handle(self, *args, **opts):
        try:
            from openpyxl import load_workbook
        except ImportError:
            raise CommandError("openpyxl o'rnatilmagan: pip install -r requirements.txt")

        yol = Path(opts['fayl'])
        if not yol.exists():
            raise CommandError(f"Fayl topilmadi: {yol}")
        if yol.suffix.lower() not in ('.xlsx', '.xlsm'):
            raise CommandError("Faqat .xlsx formatidagi fayl qabul qilinadi (Excel: Saqlash → .xlsx).")

        try:
            wb = load_workbook(yol, read_only=True, data_only=True)
        except Exception as xato:  # noqa: BLE001
            raise CommandError(f"Faylni ochib bo'lmadi: {xato}")

        if opts['varaq']:
            if opts['varaq'] not in wb.sheetnames:
                raise CommandError(f"'{opts['varaq']}' varag'i yo'q. Mavjud: {', '.join(wb.sheetnames)}")
            ws = wb[opts['varaq']]
        else:
            ws = wb.worksheets[0]

        qatorlar = list(ws.iter_rows(values_only=True))
        wb.close()
        if not qatorlar:
            raise CommandError("Varaq bo'sh.")

        # Sarlavha qatorini topish (birinchi 10 qator ichidan)
        boshlanish, xarita = 0, {}
        for i, qator in enumerate(qatorlar[:10]):
            topilgan = ustunlarni_aniqlash(qator)
            if 'nomi' in topilgan:
                boshlanish, xarita = i + 1, topilgan
                break
        if 'nomi' not in xarita:          # sarlavha yo'q — tartib bo'yicha
            xarita = {'tartib': 0, 'nomi': 1, 'turi': 2, 'soat': 3, 'bolim': 4}
            boshlanish = 0
        for kalit in ('tartib', 'nomi'):
            if kalit not in xarita:
                raise CommandError("Faylda '№' (tartib raqami) ustuni topilmadi.")

        def katak(qator, kalit):
            i = xarita.get(kalit)
            return qator[i] if i is not None and i < len(qator) else None

        qoshildi = yangilandi = ozgarishsiz = 0
        xatolar = []
        korilgan_tartiblar = {}
        bolim_tartibi = (Bolim.objects.aggregate(m=Max('tartib'))['m'] or 0)

        with transaction.atomic():
            for n, qator in enumerate(qatorlar[boshlanish:], start=boshlanish + 1):
                if not qator or all(v is None or str(v).strip() == '' for v in qator):
                    continue  # bo'sh qator

                tartib = butun_son(katak(qator, 'tartib'))
                nomi = str(katak(qator, 'nomi') or '').strip()
                turi_matn = katak(qator, 'turi')
                soat_matn = katak(qator, 'soat')
                bolim_nomi = str(katak(qator, 'bolim') or '').strip()

                if tartib is None or tartib == 0:
                    xatolar.append(f"{n}-qator: '№' noto'g'ri yoki bo'sh ({katak(qator, 'tartib')!r}).")
                    continue
                if not nomi:
                    xatolar.append(f"{n}-qator: mavzu nomi bo'sh.")
                    continue
                if tartib in korilgan_tartiblar:
                    xatolar.append(
                        f"{n}-qator: №{tartib} takrorlangan ({korilgan_tartiblar[tartib]}-qatorda ham bor)."
                    )
                    continue
                korilgan_tartiblar[tartib] = n

                turi = mashgulot_turini_aniqlash(turi_matn)
                if turi is None:
                    xatolar.append(
                        f"{n}-qator: mashg'ulot turi tushunarsiz: {turi_matn!r} "
                        f"(nazariy / amaliy / laboratoriya / o'quv amaliyoti)."
                    )
                    continue

                soat = butun_son(soat_matn)
                if soat_matn not in (None, '') and soat is None:
                    xatolar.append(f"{n}-qator: soat noto'g'ri: {soat_matn!r}.")
                    continue

                bolim = None
                if bolim_nomi:
                    bolim = Bolim.objects.filter(nomi__iexact=bolim_nomi).first()
                    if bolim is None:
                        raqam = re.match(r'\s*(\d+)', bolim_nomi)
                        if raqam:
                            yangi_tartib = int(raqam.group(1))
                        else:
                            bolim_tartibi += 1
                            yangi_tartib = bolim_tartibi
                        bolim = Bolim.objects.create(nomi=bolim_nomi, tartib=yangi_tartib)
                        self.stdout.write(f"  + Yangi bo'lim: {bolim_nomi}")

                mavzu = Mavzu.objects.filter(tartib=tartib).first()
                if mavzu is None:
                    Mavzu.objects.create(
                        tartib=tartib, nomi=nomi, mashgulot_turi=turi,
                        soat_hajmi=soat if soat is not None else 2, bolim=bolim,
                    )
                    qoshildi += 1
                    self.stdout.write(self.style.SUCCESS(f"  + {tartib}. {nomi}"))
                    continue

                eski = (mavzu.nomi, mavzu.mashgulot_turi, mavzu.soat_hajmi, mavzu.bolim_id)
                mavzu.nomi = nomi
                mavzu.mashgulot_turi = turi
                if soat is not None:
                    mavzu.soat_hajmi = soat
                if bolim is not None:
                    mavzu.bolim = bolim
                yangi = (mavzu.nomi, mavzu.mashgulot_turi, mavzu.soat_hajmi, mavzu.bolim_id)
                if eski == yangi:
                    ozgarishsiz += 1
                else:
                    mavzu.save()
                    yangilandi += 1
                    self.stdout.write(self.style.WARNING(f"  ~ {tartib}. {nomi}"))

            if opts['quruq']:
                transaction.set_rollback(True)

        # --- Natija ----------------------------------------------------------
        self.stdout.write('')
        self.stdout.write('=' * 48)
        if opts['quruq']:
            self.stdout.write(self.style.WARNING("QURUQ REJIM: bazaga hech narsa yozilmadi."))
        self.stdout.write(self.style.SUCCESS(f"Qo'shildi:      {qoshildi}"))
        self.stdout.write(self.style.WARNING(f"Yangilandi:     {yangilandi}"))
        self.stdout.write(f"O'zgarishsiz:   {ozgarishsiz}")
        if xatolar:
            self.stdout.write(self.style.ERROR(f"Xatolar:        {len(xatolar)}"))
            for x in xatolar:
                self.stdout.write(self.style.ERROR(f"  ✗ {x}"))
        else:
            self.stdout.write(self.style.SUCCESS("Xatolar:        0"))
        self.stdout.write('=' * 48)
