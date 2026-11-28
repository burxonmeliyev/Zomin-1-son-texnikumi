from django.contrib import admin
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html

from .models import SaytMalumoti

# --- Admin panel sarlavhalari ----------------------------------------------
admin.site.site_header = "RTR boshqaruv paneli"
admin.site.site_title = "RTR LMS"
admin.site.index_title = "Boshqaruv"


def _rasm_korinishi(fayl, doira=False):
    if not fayl:
        return "Rasm yuklanmagan"
    radius = '50%' if doira else '12px'
    return format_html(
        '<img src="{}" alt="" style="max-height:120px;max-width:200px;'
        'border-radius:{};object-fit:cover;box-shadow:0 4px 14px rgba(0,0,0,.12)">',
        fayl.url, radius,
    )


@admin.register(SaytMalumoti)
class SaytMalumotiAdmin(admin.ModelAdmin):
    save_on_top = True
    readonly_fields = ('logotip_korinishi', 'muallif_rasmi_korinishi', 'hero_rasm_korinishi')

    fieldsets = (
        ("Ta'lim muassasasi", {
            'fields': (
                'muassasa_nomi', 'muassasa_qisqa_nomi',
                'logotip', 'logotip_korinishi',
                ('viloyat', 'tuman'), 'manzil',
                ('telefon', 'email'), ('veb_sayt', 'telegram'),
                'xarita_havolasi',
            ),
        }),
        ("Muallif", {
            'fields': (
                'muallif_fish', 'muallif_lavozimi',
                'muallif_rasmi', 'muallif_rasmi_korinishi',
                'muallif_tajribasi', 'muallif_haqida',
            ),
        }),
        ("Raqamli ta'lim resursi", {
            'fields': (
                ('modul_kodi', 'fan_nomi'), ('talim_darajasi', 'fan_turi'),
                'nominatsiya', ('soat_hajmi', 'kredit'), 'oquv_yili',
                'tavsif', 'hero_rasm', 'hero_rasm_korinishi',
            ),
        }),
        ("Mutaxassislik va modul", {
            'fields': (
                'talim_yonalishi',
                ('mutaxassislik_kodi', 'mutaxassislik_nomi'),
                'kvalifikatsiya',
                ('prerekvizit', 'korekvizit'),
            ),
        }),
        ("Ko'rik-tanlov", {
            'fields': ('tanlov_nomi', 'tanlov_yili'),
        }),
    )

    @admin.display(description="Logotip ko'rinishi")
    def logotip_korinishi(self, obj):
        return _rasm_korinishi(obj.logotip)

    @admin.display(description="Rasm ko'rinishi")
    def muallif_rasmi_korinishi(self, obj):
        return _rasm_korinishi(obj.muallif_rasmi, doira=True)

    @admin.display(description="Bosh sahifa rasmi ko'rinishi")
    def hero_rasm_korinishi(self, obj):
        return _rasm_korinishi(obj.hero_rasm)

    # --- Singleton: qo'shish va o'chirish taqiqlangan -----------------------
    def has_add_permission(self, request):
        return not SaytMalumoti.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        """Ro'yxat o'rniga to'g'ridan-to'g'ri tahrirlash sahifasi."""
        obj = SaytMalumoti.load()
        return redirect(reverse('admin:core_saytmalumoti_change', args=[obj.pk]))
