from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from .ruxsatlar import RUXSATLAR, foydalanuvchi_ruxsatlari, panelga_kira_oladi


def superadmin_kerak(view):
    """Faqat super admin (is_superuser) uchun — masalan adminlarni tayinlash."""
    @login_required
    @wraps(view)
    def ichki(request, *args, **kwargs):
        if not request.user.is_superuser:
            if panelga_kira_oladi(request.user):
                messages.error(request, "Bu amal faqat super admin uchun.")
                return redirect('superadmin:bosh')
            messages.error(request, "Super admin paneli faqat administrator uchun.")
            return redirect('accounts:kabinet')
        return view(request, *args, **kwargs)
    return ichki


def ruxsat_kerak(*kodlar):
    """
    Super admin yoki shu ruxsat(lar)ning kamida bittasi berilgan admin uchun.
    Kod ko'rsatilmasa — panelga kira oladigan har qanday admin.
    """
    def dekorator(view):
        @login_required
        @wraps(view)
        def ichki(request, *args, **kwargs):
            user = request.user
            if not panelga_kira_oladi(user):
                messages.error(request, "Super admin paneli faqat administrator uchun.")
                return redirect('accounts:kabinet')
            if kodlar and not (foydalanuvchi_ruxsatlari(user) & set(kodlar)):
                messages.error(request, f"Sizda «{RUXSATLAR[kodlar[0]]}» ruxsati yo'q. Super adminga murojaat qiling.")
                return redirect('superadmin:bosh')
            return view(request, *args, **kwargs)
        return ichki
    return dekorator
