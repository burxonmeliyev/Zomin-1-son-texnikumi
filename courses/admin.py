from django import forms
from django.contrib import admin
from django.db import models
from django.db.models import Count
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.text import Truncator

from .models import (
    Adabiyot, AmaliyMashq, Atama, BaholashIndikatori, BaholashKriteriyasi, ImtihonTalabi,
    Material, Mavzu, Modul, OqitishNatijasi,
)
from .statistika import tayyorlik_hisoboti
from .widgets import BoyMatnWidget

TURI_RANGLARI = {
    Mavzu.MashgulotTuri.NAZARIY: ('#1E5EFF', '#DBE6FF'),
    Mavzu.MashgulotTuri.AMALIY: ('#047857', '#D1FAE5'),
    Mavzu.MashgulotTuri.LABORATORIYA: ('#6D28D9', '#EDE9FE'),
    Mavzu.MashgulotTuri.ISHLAB_CHIQARISH: ('#BE185D', '#FCE7F3'),
    Mavzu.MashgulotTuri.MUSTAQIL: ('#B45309', '#FEF3C7'),
}
BELGI = ('display:inline-block;padding:3px 10px;border-radius:999px;font-weight:700;'
         'white-space:nowrap;background:{};color:{}')


def foiz_belgisi(foiz):
    """Qizil <50%, sariq 50–99%, yashil 100%."""
    if foiz >= 100:
        rang, fon = '#047857', '#D1FAE5'
    elif foiz >= 50:
        rang, fon = '#B45309', '#FEF3C7'
    else:
        rang, fon = '#B91C1C', '#FEE2E2'
    return format_html('<span style="' + BELGI + ';min-width:52px;text-align:center">{}%</span>', fon, rang, foiz)


def qisqa(matn, n=90):
    return Truncator(matn).chars(n)


KICHIK_MATN = {models.TextField: {'widget': forms.Textarea(attrs={'rows': 2, 'cols': 60})}}


# ==========================================================================
# Modul (singleton)
# ==========================================================================
@admin.register(Modul)
class ModulAdmin(admin.ModelAdmin):
    save_on_top = True
    fieldsets = (
        ("Pasport", {
            'fields': (
                ('mutaxassislik_kodi', 'mutaxassislik_nomi'), 'kvalifikatsiya',
                ('modul_turi', 'modul_kodi'), 'modul_nomi',
                ('hajmi', 'kredit', 'davomiyligi'),
                ('prerekvizit', 'korekvizit'),
            ),
        }),
        ("Soatlar", {
            'fields': (
                ('nazariy_soat', 'amaliy_soat', 'laboratoriya_soat'),
                ('ishlab_chiqarish_soat', 'mustaqil_soat'),
                'soatlar_holati',
            ),
        }),
        ("Mazmun va usullar", {
            'fields': ('mazmuni', 'oqitish_shakllari', 'oqitish_usullari'),
        }),
        ("Tuzuvchilar", {
            'fields': ('tuzuvchi', 'taqrizchi', 'namunaviy_dastur_asosi', 'tasdiqlagan'),
        }),
    )
    readonly_fields = ('soatlar_holati',)
    formfield_overrides = {models.TextField: {'widget': forms.Textarea(attrs={'rows': 4, 'cols': 90})}}

    @admin.display(description="Tekshiruv")
    def soatlar_holati(self, obj):
        if not obj or not obj.pk:
            return "—"
        jami = obj.jami_soat
        auditoriya = jami - obj.mustaqil_soat
        if obj.hajmi and obj.hajmi not in (jami, auditoriya):
            return format_html(
                '<b style="color:#B91C1C">⚠ Modul hajmi {} soat, lekin turlar bo\'yicha: auditoriya {} soat, '
                'mustaqil ta\'lim bilan jami {} soat.</b>',
                obj.hajmi, auditoriya, jami,
            )
        return format_html(
            '<b style="color:#047857">✔ Auditoriya: {} soat · mustaqil ta\'lim bilan jami: {} soat</b>',
            auditoriya, jami,
        )

    def has_add_permission(self, request):
        return not Modul.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = Modul.joriy()
        if obj is None:
            return redirect(reverse('admin:courses_modul_add'))
        return redirect(reverse('admin:courses_modul_change', args=[obj.pk]))


# ==========================================================================
# O'qitish natijasi → indikatorlar (inline)
# ==========================================================================
class IndikatorInline(admin.TabularInline):
    model = BaholashIndikatori
    extra = 1
    fields = ('kodi', 'matni', 'kriteriyalar_soni')
    readonly_fields = ('kriteriyalar_soni',)
    show_change_link = True
    formfield_overrides = KICHIK_MATN

    @admin.display(description="Kriteriyalar")
    def kriteriyalar_soni(self, obj):
        if not obj or not obj.pk:
            return "—"
        n = obj.kriteriyalar.count()
        rang = '#047857' if n == 4 else '#B91C1C'
        return format_html('<b style="color:{}">{} / 4</b>', rang, n)


@admin.register(OqitishNatijasi)
class OqitishNatijasiAdmin(admin.ModelAdmin):
    inlines = [IndikatorInline]
    list_display = ('raqami', 'qisqa_matn', 'indikatorlar_soni', 'mavzular_soni')
    list_display_links = ('qisqa_matn',)
    search_fields = ('matni',)
    formfield_overrides = {models.TextField: {'widget': forms.Textarea(attrs={'rows': 3, 'cols': 90})}}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _ind=Count('indikatorlar', distinct=True),
            _mav=Count('indikatorlar__mavzular', distinct=True),
        )

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        modul = Modul.joriy()
        if modul:
            initial.setdefault('modul', modul.pk)
        return initial

    @admin.display(description="O'qitish natijasi")
    def qisqa_matn(self, obj):
        return qisqa(obj.matni, 120)

    @admin.display(description="Indikatorlar", ordering='_ind')
    def indikatorlar_soni(self, obj):
        return obj._ind

    @admin.display(description="Mavzular", ordering='_mav')
    def mavzular_soni(self, obj):
        return obj._mav


# ==========================================================================
# Indikator → kriteriyalar (inline, 4 qator: 5/4/3/2)
# ==========================================================================
class KriteriyaInline(admin.TabularInline):
    model = BaholashKriteriyasi
    max_num = 4
    fields = ('baho', 'tavsifi')
    formfield_overrides = {models.TextField: {'widget': forms.Textarea(attrs={'rows': 2, 'cols': 90})}}

    def get_extra(self, request, obj=None, **kwargs):
        mavjud = obj.kriteriyalar.count() if obj and obj.pk else 0
        return max(4 - mavjud, 0)


@admin.register(BaholashIndikatori)
class BaholashIndikatoriAdmin(admin.ModelAdmin):
    inlines = [KriteriyaInline]
    list_display = ('kodi', 'natija_raqami', 'qisqa_matn', 'kriteriyalar_soni', 'mavzular_soni')
    list_display_links = ('kodi', 'qisqa_matn')
    list_filter = ('natija',)
    search_fields = ('kodi', 'matni')
    list_select_related = ('natija',)
    formfield_overrides = {models.TextField: {'widget': forms.Textarea(attrs={'rows': 3, 'cols': 90})}}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _kr=Count('kriteriyalar', distinct=True), _mav=Count('mavzular', distinct=True),
        )

    def get_formset_kwargs(self, request, obj, inline, prefix):
        """Bo'sh qatorlarga baho avtomatik qo'yiladi: 5, 4, 3, 2."""
        kwargs = super().get_formset_kwargs(request, obj, inline, prefix)
        if isinstance(inline, KriteriyaInline) and request.method == 'GET':
            mavjud = set(obj.kriteriyalar.values_list('baho', flat=True)) if obj and obj.pk else set()
            kwargs['initial'] = [{'baho': b} for b in (5, 4, 3, 2) if b not in mavjud]
        return kwargs

    @admin.display(description="Natija", ordering='natija__raqami')
    def natija_raqami(self, obj):
        return obj.natija.raqami

    @admin.display(description="Baholash indikatori")
    def qisqa_matn(self, obj):
        return qisqa(obj.matni, 110)

    @admin.display(description="Kriteriyalar", ordering='_kr')
    def kriteriyalar_soni(self, obj):
        rang = '#047857' if obj._kr == 4 else '#B91C1C'
        return format_html('<b style="color:{}">{} / 4</b>', rang, obj._kr)

    @admin.display(description="Mavzular", ordering='_mav')
    def mavzular_soni(self, obj):
        return obj._mav


@admin.register(BaholashKriteriyasi)
class BaholashKriteriyasiAdmin(admin.ModelAdmin):
    list_display = ('indikator', 'baho', 'qisqa_tavsif')
    list_filter = ('baho', 'indikator__natija')
    search_fields = ('tavsifi', 'indikator__kodi')
    list_select_related = ('indikator',)

    @admin.display(description="Kriteriya")
    def qisqa_tavsif(self, obj):
        return qisqa(obj.tavsifi, 110)


# ==========================================================================
# Mavzu + materiallar
# ==========================================================================
class MaterialInline(admin.TabularInline):
    model = Material
    extra = 1
    fields = ('tartib', 'turi', 'sarlavha', 'fayl', 'havola', 'izoh', 'fayl_malumoti')
    readonly_fields = ('fayl_malumoti',)
    formfield_overrides = {models.TextField: {'widget': forms.Textarea(attrs={'rows': 2, 'cols': 28})}}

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


class AtamaInline(admin.TabularInline):
    model = Atama
    extra = 1
    fields = ('atama', 'inglizcha', 'tarifi', 'havola')
    formfield_overrides = {models.TextField: {'widget': forms.Textarea(attrs={'rows': 2, 'cols': 40})}}


class MashqInline(admin.StackedInline):
    model = AmaliyMashq
    extra = 0
    fields = (('turi', 'sarlavha', 'ball', 'tartib'), 'topshiriq', ('variantlar', 'togri_javob'),
              ('bajarish_tartibi', 'kutilgan_natija'), ('fayl', 'havola'))
    formfield_overrides = {models.TextField: {'widget': forms.Textarea(attrs={'rows': 3, 'cols': 40})}}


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
    inlines = [MaterialInline, AtamaInline, MashqInline]
    save_on_top = True
    list_per_page = 100
    autocomplete_fields = ('indikator',)

    list_display = (
        'tartib', 'indikator_kodi', 'turi_belgisi', 'nomi', 'soat',
        'materiallar_soni', 'toliqlik', 'holati',
    )
    list_display_links = ('nomi',)
    list_editable = ('holati',)
    list_filter = ('indikator__natija', 'indikator', 'mashgulot_turi', 'holati')
    search_fields = ('nomi',)
    readonly_fields = ('tarkib_royxati', 'yaratilgan', 'yangilangan')

    fieldsets = (
        ("Asosiy", {
            'fields': (
                'indikator', ('tartib', 'soat'), 'mashgulot_turi', 'nomi', 'slug',
                'holati', 'tarkib_royxati', ('yaratilgan', 'yangilangan'),
            ),
        }),
        ("Mazmun", {'fields': ('maqsad', 'reja', 'bayon')}),
        ("Nazorat", {'fields': ('nazorat_savollari',)}),
    )

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related('indikator')
            .annotate(_materiallar=Count('materiallar', distinct=True))
            .prefetch_related('materiallar')
        )

    @admin.display(description="Indikator", ordering='indikator__kod_tartibi')
    def indikator_kodi(self, obj):
        return obj.indikator.kodi if obj.indikator else "—"

    @admin.display(description="Mashg'ulot turi", ordering='mashgulot_turi')
    def turi_belgisi(self, obj):
        rang, fon = TURI_RANGLARI.get(obj.mashgulot_turi, ('#334155', '#E2E8F0'))
        return format_html('<span style="' + BELGI + '">{}</span>', fon, rang, obj.get_mashgulot_turi_display())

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


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ('sarlavha', 'mavzu', 'turi', 'kengaytma_belgisi', 'hajm_korinishi', 'tartib')
    list_filter = ('turi', 'mavzu__indikator__natija')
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


# ==========================================================================
# Imtihon talablari va adabiyotlar
# ==========================================================================
@admin.register(ImtihonTalabi)
class ImtihonTalabiAdmin(admin.ModelAdmin):
    list_display = ('tartib', 'turi', 'qisqa_matn')
    list_display_links = ('qisqa_matn',)
    list_editable = ('tartib', 'turi')
    list_filter = ('turi',)
    search_fields = ('matni',)

    @admin.display(description="Talab")
    def qisqa_matn(self, obj):
        return qisqa(obj.matni, 120)


@admin.register(Adabiyot)
class AdabiyotAdmin(admin.ModelAdmin):
    list_display = ('tartib', 'turi', 'qisqa_matn', 'havola')
    list_display_links = ('qisqa_matn',)
    list_editable = ('tartib',)
    list_filter = ('turi',)
    search_fields = ('matni',)

    @admin.display(description="Manba")
    def qisqa_matn(self, obj):
        return qisqa(obj.matni, 120)
