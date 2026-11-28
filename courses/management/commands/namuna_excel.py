"""
Mavzular importi uchun namuna Excel fayl yaratish.

    python manage.py namuna_excel                     # mavzular_namuna.xlsx
    python manage.py namuna_excel mavzular.xlsx       # boshqa nom bilan
    python manage.py namuna_excel mavzular.xlsx --ustiga-yozish
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

SARLAVHALAR = ["№", "Mavzu nomi", "Mashg'ulot turi", "Soat", "Bo'lim (ixtiyoriy)"]

# NAMUNA mavzular ("Kompyuter tizimlari" moduli, jami 70 soat).
# Haqiqiy o'quv dasturingizdagi mavzular bilan almashtiring.
NAMUNA = [
    (1, "Kompyuter tizimlari haqida umumiy tushuncha", "Nazariy", 4, "1-bo'lim. Kompyuter tizimlari asoslari"),
    (2, "Kompyuter arxitekturasi va ishlash prinsiplari", "Nazariy", 6, "1-bo'lim. Kompyuter tizimlari asoslari"),
    (3, "Protsessorlar: turlari va asosiy tavsiflari", "Nazariy", 6, "1-bo'lim. Kompyuter tizimlari asoslari"),
    (4, "Xotira qurilmalari", "Nazariy", 6, "1-bo'lim. Kompyuter tizimlari asoslari"),
    (5, "Ona plata va kengaytirish platalari", "Nazariy", 4, "1-bo'lim. Kompyuter tizimlari asoslari"),
    (6, "Kiritish-chiqarish qurilmalari", "Nazariy", 4, "1-bo'lim. Kompyuter tizimlari asoslari"),
    (7, "Kompyuterni yig'ish va ulash", "Amaliy", 8, "2-bo'lim. Amaliy ishlar"),
    (8, "BIOS/UEFI sozlamalari", "Amaliy", 6, "2-bo'lim. Amaliy ishlar"),
    (9, "Operatsion tizimni o'rnatish", "Laboratoriya", 8, "2-bo'lim. Amaliy ishlar"),
    (10, "Drayverlar va dasturiy ta'minotni o'rnatish", "Laboratoriya", 6, "2-bo'lim. Amaliy ishlar"),
    (11, "Kompyuter tizimlariga texnik xizmat ko'rsatish", "Amaliy", 6, "2-bo'lim. Amaliy ishlar"),
    (12, "Nosozliklarni aniqlash va bartaraf etish", "O'quv amaliyoti", 6, "2-bo'lim. Amaliy ishlar"),
]

YORIQNOMA = [
    "MAVZULARNI IMPORT QILISH BO'YICHA YO'RIQNOMA",
    "",
    "1. «Mavzular» varag'ini o'z o'quv dasturingiz bo'yicha to'ldiring.",
    "2. Sarlavha qatorini (1-qator) o'zgartirmang.",
    "3. № — mavzuning tartib raqami (butun son, takrorlanmasin).",
    "   Bazada shu raqamli mavzu bo'lsa — yangilanadi, bo'lmasa — qo'shiladi.",
    "4. Mashg'ulot turi: Nazariy / Amaliy / Laboratoriya / O'quv amaliyoti",
    "   (ro'yxatdan tanlang).",
    "5. Soat — butun son. Bo'sh qoldirilsa, yangi mavzu uchun 2 soat olinadi.",
    "6. Bo'lim — ixtiyoriy. Yangi bo'lim nomi yozilsa, avtomatik yaratiladi.",
    "7. Faylni .xlsx formatida saqlang va terminalda bajaring:",
    "",
    "   python manage.py import_mavzular mavzular_namuna.xlsx --quruq   (avval tekshirish)",
    "   python manage.py import_mavzular mavzular_namuna.xlsx           (import)",
    "",
    "Eslatma: bu fayldagi mavzular NAMUNA, ularni haqiqiy dasturingiz bilan almashtiring.",
]


class Command(BaseCommand):
    help = "Mavzular importi uchun namuna Excel (.xlsx) fayl yaratadi."

    def add_arguments(self, parser):
        parser.add_argument('chiqish', nargs='?', default='mavzular_namuna.xlsx', help="Fayl nomi")
        parser.add_argument('--ustiga-yozish', action='store_true', help="Fayl mavjud bo'lsa, ustiga yozish")

    def handle(self, *args, **opts):
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
            from openpyxl.worksheet.datavalidation import DataValidation
        except ImportError:
            raise CommandError("openpyxl o'rnatilmagan: pip install -r requirements.txt")

        yol = Path(opts['chiqish'])
        if yol.suffix.lower() != '.xlsx':
            yol = yol.with_suffix('.xlsx')
        if yol.exists() and not opts['ustiga_yozish']:
            raise CommandError(f"{yol} allaqachon mavjud. Ustiga yozish uchun: --ustiga-yozish")

        wb = Workbook()
        ws = wb.active
        ws.title = "Mavzular"

        chiziq = Side(style='thin', color='CBD5E1')
        chegara = Border(left=chiziq, right=chiziq, top=chiziq, bottom=chiziq)

        ws.append(SARLAVHALAR)
        for katak in ws[1]:
            katak.font = Font(bold=True, color='FFFFFF')
            katak.fill = PatternFill('solid', fgColor='1E5EFF')
            katak.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            katak.border = chegara
        ws.row_dimensions[1].height = 28

        for qator in NAMUNA:
            ws.append(list(qator))
        for qator in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for katak in qator:
                katak.border = chegara
                katak.alignment = Alignment(vertical='center', wrap_text=True)
            qator[0].alignment = Alignment(horizontal='center', vertical='center')
            qator[3].alignment = Alignment(horizontal='center', vertical='center')

        for harf, kenglik in zip('ABCDE', (6, 55, 20, 8, 42)):
            ws.column_dimensions[harf].width = kenglik
        ws.freeze_panes = 'A2'

        # Mashg'ulot turi uchun ochiluvchi ro'yxat
        dv = DataValidation(
            type='list', formula1='"Nazariy,Amaliy,Laboratoriya,O\'quv amaliyoti"',
            allow_blank=True, showErrorMessage=True,
            errorTitle="Noto'g'ri qiymat", error="Ro'yxatdan tanlang",
        )
        ws.add_data_validation(dv)
        dv.add('C2:C500')

        # Yo'riqnoma varag'i (jami soat shu yerda — "Mavzular" varag'ida
        # ortiqcha qator bo'lmasligi uchun)
        yr = wb.create_sheet("Yo'riqnoma")
        for satr in YORIQNOMA:
            yr.append([satr])
        yr.append([])
        yr.append(["«Mavzular» varag'idagi jami soat:"])
        jami = yr.cell(row=yr.max_row, column=2, value="=SUM(Mavzular!D2:D500)")
        jami.font = Font(bold=True)
        yr.column_dimensions['B'].width = 12
        yr['A1'].font = Font(bold=True, size=13, color='1E5EFF')
        yr.column_dimensions['A'].width = 95

        wb.save(yol)
        self.stdout.write(self.style.SUCCESS(f"Namuna fayl yaratildi: {yol.resolve()}"))
        self.stdout.write(f"Ichida {len(NAMUNA)} ta namuna mavzu ({sum(q[3] for q in NAMUNA)} soat).")
        self.stdout.write(f"Import: python manage.py import_mavzular {yol.name}")
