"""Rollar bo'yicha huquqlar: o'qituvchilar guruhi va view dekoratori."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

OQITUVCHI_GURUHI = "O'qituvchilar"

# O'qituvchi admin panelda boshqara oladigan modellar: {model: [amallar]}
OQITUVCHI_HUQUQLARI = {
    'courses': {
        'mavzu': ['view', 'add', 'change'],
        'material': ['view', 'add', 'change', 'delete'],
        'atama': ['view', 'add', 'change', 'delete'],
        'amaliymashq': ['view', 'add', 'change', 'delete'],
        'oqitishnatijasi': ['view', 'add', 'change'],
        'baholashindikatori': ['view', 'add', 'change'],
        'baholashkriteriyasi': ['view', 'add', 'change', 'delete'],
        'imtihontalabi': ['view', 'add', 'change', 'delete'],
        'adabiyot': ['view', 'add', 'change', 'delete'],
        'modul': ['view', 'change'],
    },
}


def oqituvchi_guruhini_sozlash():
    """'O'qituvchilar' guruhini yaratadi va huquqlarini yangilaydi (idempotent)."""
    from django.contrib.auth.models import Group, Permission

    guruh, _ = Group.objects.get_or_create(name=OQITUVCHI_GURUHI)
    kodlar = [
        (ilova, f"{amal}_{model}")
        for ilova, modellar in OQITUVCHI_HUQUQLARI.items()
        for model, amallar in modellar.items()
        for amal in amallar
    ]
    huquqlar = [
        p for p in Permission.objects.select_related('content_type')
        if (p.content_type.app_label, p.codename) in kodlar
    ]
    guruh.permissions.set(huquqlar)
    return guruh


def profil_olish(user):
    """
    Foydalanuvchi profili. Profilsiz superuser / staff (masalan createsuperuser
    bilan yaratilgan admin) uchun tasdiqlangan o'qituvchi profili avtomatik yaratiladi.
    """
    from .models import Profil

    if not user.is_authenticated:
        return None
    try:
        return user.profil
    except Profil.DoesNotExist:
        if user.is_superuser or user.is_staff:
            return Profil.objects.create(user=user, rol=Profil.Rol.OQITUVCHI, tasdiqlangan=True)
        return Profil.objects.create(user=user, rol=Profil.Rol.TALABA, tasdiqlangan=True)


def rol_kerak(rol):
    """View faqat ko'rsatilgan rol uchun: @rol_kerak('oqituvchi')"""
    def dekorator(view):
        @login_required
        @wraps(view)
        def ichki(request, *args, **kwargs):
            profil = profil_olish(request.user)
            if profil.rol != rol:
                messages.error(request, "Bu sahifa sizning rolingiz uchun mo'ljallanmagan.")
                return redirect('accounts:kabinet')
            return view(request, *args, **kwargs)
        return ichki
    return dekorator
