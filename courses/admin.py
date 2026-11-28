from django import forms
from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html, format_html_join

from .models import Bolim, Material, Mavzu
from .statistika import tayyorlik_hisoboti
from .widgets import BoyMatnWidget


def foiz_belgisi(foiz):
    """Rangli belgi: qizil <50%, sariq 50–99%, yashil 100%."""
    if foiz >= 100:
        rang, fon = '#047857', '#D1FAE5'
    elif foiz >= 50:
        rang, fon = '#B45309', '#FEF3C7'
    else:
        rang, fon = '#B91C1C', '#FEE2E2'
    return format_html(
        '<span style="display:inline-block;min-width:52px;padding:3px 10px;border-radius:999px;'
        'background:{};color:{};font-weight:700;text-align:center">{}%</span>',
        fon, rang, foiz,
    )


# ==========================================================================
# Bo'lim
# ==========================================================================
@admin.register(Bolim)
class BolimAdmin(admin.ModelAdmin):
    list_display = ('tartib', 'nomi', 'mavzular_soni')
    list_display_links = ('nomi',)
    list_editable = ('tartib',)
    search_fields = ('nomi',)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_mavzular=Count('mavzular'))

    @admin.display(description="Mavzular soni", ordering='_mavzular')
    def mavzular_soni(self, obj):
        return obj._mavzular


# ==========================================================================
# Mavzu + materiallar (inline)
# ==========================================================================
class MaterialInline(admin.TabularInline):
    model = Material
    extra = 1
    fields = ('tartib', 'turi', 'sarlavha', 'fayl', 'havola', 'izoh', 'fayl_malumoti')
    readonly_fields = ('fayl_malumoti',)
    formfield_overrides = {
        Material._meta.get_field('izoh').__class__: {
            'widget': forms.Textarea(attrs={'rows': 2, 'cols': 28}),
        },
    }

    @admin.display(description="Fayl")
    def fayl_malumoti(self, obj):
        if not obj or not obj.pk:
            return "—"
        if obj.fayl:
            return format_html(
                '<a href="{}" target="_blank"><b>{}</b></a> · {}',
                obj.fayl.url, obj.kengaytma.upper() or 'fayl', obj.hajm_matn or 'topilmadi',
            )
        if obj.havola:
            return format_html('<a href="{}" target="_blank">Havola ↗</a>', obj.havola)
        return "—"


class MavzuAdminForm(forms.ModelForm):
    class Meta:
        model = Mavzu
        fields = '__all__'
        widgets = {
            'bayon': BoyMatnWidget(),
            'maqsad': forms.Textarea(attrs={'rows': 3}),
            'reja': forms.Textarea(attrs={'rows': 5, 'placeholder': "1. Birinchi band\n2. Ikkinchi band"}),
            'nazorat_savollari': forms.Textarea(attrs={'rows': 6, 'placeholder': "Har bir savol yangi qatordan"}),
        }


@admin.register(Mavzu)
class MavzuAdmin(admin.ModelAdmin):
    form = MavzuAdminForm
    inlines = [MaterialInline]
    save_on_top = True
    list_per_page = 50

    list_display = (
        'tartib', 'nomi', 'mashgulot_turi', 'soat_hajmi',
        'materiallar_soni', 'toliqlik', 'holati',
    )
    list_display_links = ('nomi',)
    list_editable = ('tartib', 'holati')
    list_filter = ('bolim', 'mashgulot_turi', 'holati')
    search_fields = ('nomi',)
    readonly_fields = ('tarkib_royxati', 'yaratilgan', 'yangilangan')

    fieldsets = (
        ("Asosiy", {
            'fields': (
                'bolim', ('tartib', 'soat_hajmi'), 'nomi', 'slug',
                'mashgulot_turi', 'holati', 'tarkib_royxati',
                ('yaratilgan', 'yangilangan'),
            ),
        }),
        ("Mazmun", {
            'fields': ('maqsad', 'reja', 'bayon'),
        }),
        ("Nazorat", {
            'fields': ('nazorat_savollari',),
        }),
    )

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(_materiallar=Count('materiallar', distinct=True))
            .prefetch_related('materiallar')
        )

    @admin.display(description="Materiallar", ordering='_materiallar')
    def materiallar_soni(self, obj):
        return obj._materiallar

    @admin.display(description="To'liqlik")
    def toliqlik(self, obj):
        return foiz_belgisi(obj.toliqlik_foizi)

    @admin.display(description="Tarkibiy qismlar")
    def tarkib_royxati(self, obj):
        if not obj or not obj.pk:
            return "Mavzu saqlangandan keyin ko'rinadi."
        qatorlar = format_html_join(
            '', '<li style="list-style:none;margin:2px 0">{} {}</li>',
            (('✅' if bor else '⬜', nomi) for nomi, bor in obj.tarkib_holati()),
        )
        return format_html(
            '<div>{}</div><ul style="margin:8px 0 0;padding:0">{}</ul>',
            foiz_belgisi(obj.toliqlik_foizi), qatorlar,
        )

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['hisobot'] = tayyorlik_hisoboti()
        return super().changelist_view(request, extra_context=extra_context)


# ==========================================================================
# Materiallar (alohida ro'yxat)
# ==========================================================================
@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ('sarlavha', 'mavzu', 'turi', 'kengaytma_belgisi', 'hajm_korinishi', 'tartib')
    list_filter = ('turi', 'mavzu__bolim', 'mavzu')
    search_fields = ('sarlavha', 'mavzu__nomi')
    list_select_related = ('mavzu',)
    autocomplete_fields = ('mavzu',)

    @admin.display(description="Kengaytma")
    def kengaytma_belgisi(self, obj):
        if obj.kengaytma:
            return obj.kengaytma.upper()
        return "havola" if obj.havola else "—"

    @admin.display(description="Hajmi")
    def hajm_korinishi(self, obj):
        return obj.hajm_matn or "—"
