from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html

from .models import Profil

User = get_user_model()


@admin.register(Profil)
class ProfilAdmin(admin.ModelAdmin):
    list_display = ('toliq_ism_ustun', 'login', 'rol_belgisi', 'guruh', 'kurs', 'telefon', 'tasdiqlangan', 'yaratilgan')
    list_filter = ('rol', 'tasdiqlangan', 'kurs', 'guruh')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'guruh', 'telefon')
    list_select_related = ('user',)
    list_editable = ('tasdiqlangan',)
    readonly_fields = ('yaratilgan',)
    actions = ('tasdiqlash', 'tasdiqni_bekor_qilish')
    fieldsets = (
        (None, {'fields': ('user', 'rol', 'tasdiqlangan', 'yaratilgan')}),
        ("Shaxsiy ma'lumotlar", {'fields': ('otasining_ismi', 'telefon')}),
        ("Talaba", {'fields': ('guruh', 'kurs')}),
        ("O'qituvchi", {'fields': ('lavozim',)}),
    )

    @admin.display(description="F.I.Sh", ordering='user__last_name')
    def toliq_ism_ustun(self, obj):
        return obj.toliq_ism

    @admin.display(description="Login", ordering='user__username')
    def login(self, obj):
        return obj.user.username

    @admin.display(description="Rol", ordering='rol')
    def rol_belgisi(self, obj):
        if obj.talabami:
            rang, fon = '#12406E', '#DCE7F5'
        elif obj.tasdiqlangan:
            rang, fon = '#1F6F5C', '#D7EFE8'
        else:
            rang, fon = '#8A6A22', '#F5ECD7'
        matn = obj.get_rol_display() + ('' if obj.talabami or obj.tasdiqlangan else " · kutilmoqda")
        return format_html(
            '<span style="padding:3px 10px;border-radius:3px;font-weight:600;background:{};color:{}">{}</span>',
            fon, rang, matn,
        )

    @admin.action(description="Tanlangan o'qituvchilarni tasdiqlash")
    def tasdiqlash(self, request, queryset):
        n = 0
        for p in queryset.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=False):
            p.tasdiqlangan = True
            p.save()               # signal: is_staff + "O'qituvchilar" guruhi
            n += 1
        self.message_user(request, f"{n} ta o'qituvchi tasdiqlandi.", messages.SUCCESS)

    @admin.action(description="Tasdiqni bekor qilish (panelga kirish yopiladi)")
    def tasdiqni_bekor_qilish(self, request, queryset):
        n = 0
        for p in queryset.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=True):
            p.tasdiqlangan = False
            p.save()
            n += 1
        self.message_user(request, f"{n} ta o'qituvchining tasdig'i bekor qilindi.", messages.WARNING)


class ProfilInline(admin.StackedInline):
    model = Profil
    can_delete = False
    extra = 0
    fields = ('rol', 'tasdiqlangan', 'otasining_ismi', 'telefon', 'guruh', 'kurs', 'lavozim')


admin.site.unregister(User)


@admin.register(User)
class FoydalanuvchiAdmin(UserAdmin):
    inlines = [ProfilInline]
    list_display = ('username', 'last_name', 'first_name', 'rol', 'is_staff', 'is_active', 'last_login')
    list_select_related = ('profil',)
    list_filter = ('profil__rol', 'is_staff', 'is_active')

    @admin.display(description="Rol", ordering='profil__rol')
    def rol(self, obj):
        try:
            return obj.profil.get_rol_display()
        except Profil.DoesNotExist:
            return "—"
