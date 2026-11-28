"""
Ishchi dastur importi uchun bo'sh Excel shablon yaratish
(barcha varaqlar va sarlavhalar tayyor, faqat to'ldirasiz).

    python manage.py dastur_shablon                                  # data/dastur_shablon.xlsx
    python manage.py dastur_shablon data/kompyuter_tizimlari_dastur.xlsx
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from courses.dastur_excel import MODUL_MAYDONLARI, VARAQLAR

KENGLIKLAR = {
    'modul': (42, 90),
    'natija': (6, 100),
    'indikator': (8, 10, 100),
    'mavzu': (10, 15, 18, 70, 8),
    'kriter': (15, 10, 100),
    'imtihon': (14, 100),
    'adabiyot': (12, 100),
}
ROYXATLAR = {
    ('mavzu', 'C'): '"nazariy,amaliy,laboratoriya,ishlab chiqarish,mustaqil"',
    ('kriter', 'B'): '"5,4,3,2"',
    ('imtihon', 'A'): '"nazariy,amaliy,xavfsizlik"',
    ('adabiyot', 'A'): '"asosiy,internet"',
}


class Command(BaseCommand):
    help = "Ishchi dastur importi uchun bo'sh Excel shablon yaratadi."

    def add_arguments(self, parser):
        parser.add_argument('chiqish', nargs='?', default='data/dastur_shablon.xlsx')
        parser.add_argument('--ustiga-yozish', action='store_true')

    def handle(self, *args, **opts):
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.worksheet.datavalidation import DataValidation

        yol = Path(opts['chiqish']).with_suffix('.xlsx')
        if yol.exists() and not opts['ustiga_yozish']:
            raise CommandError(f"{yol} allaqachon mavjud. Ustiga yozish uchun: --ustiga-yozish")
        yol.parent.mkdir(parents=True, exist_ok=True)

        wb = Workbook()
        wb.remove(wb.active)
        for kalit, nomi, sarlavhalar in VARAQLAR:
            ws = wb.create_sheet(nomi)
            ws.append(sarlavhalar)
            for k in ws[1]:
                k.font = Font(bold=True, color='FFFFFF')
                k.fill = PatternFill('solid', fgColor='0B2A4A')
                k.alignment = Alignment(vertical='center', wrap_text=True)
            ws.freeze_panes = 'A2'
            for i, w in enumerate(KENGLIKLAR[kalit]):
                ws.column_dimensions['ABCDE'[i]].width = w
            if kalit == 'modul':
                for maydon_nomi, _ in MODUL_MAYDONLARI:
                    ws.append([maydon_nomi, None])
                ws.append([])
                ws.append(["Eslatma: «O'qitish shakllari» va «O'qitish usullari» — ';' bilan ajrating."])
            if kalit in ('indikator', 'mavzu', 'kriter'):
                ustun = 'A' if kalit in ('indikator', 'kriter') else 'B'
                for r in range(2, 300):
                    ws[f'{ustun}{r}'].number_format = '@'   # "1.10" son bo'lib qolmasin
            for (k, ustun), formula in ROYXATLAR.items():
                if k == kalit:
                    dv = DataValidation(type='list', formula1=formula, allow_blank=True)
                    ws.add_data_validation(dv)
                    dv.add(f'{ustun}2:{ustun}500')
        wb.save(yol)
        self.stdout.write(self.style.SUCCESS(f"Shablon yaratildi: {yol.resolve()}"))
        self.stdout.write(f"To'ldirgach: python manage.py import_dastur {yol.as_posix()}")
