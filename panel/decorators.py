from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from accounts.permissions import profil_olish


def oqituvchi_kerak(view):
    """Faqat tasdiqlangan o'qituvchi yoki administrator uchun."""
    @login_required
    @wraps(view)
    def ichki(request, *args, **kwargs):
        user = request.user
        if user.is_superuser:
            return view(request, *args, **kwargs)
        profil = profil_olish(user)
        if profil.faol_oqituvchi:
            return view(request, *args, **kwargs)
        if profil.oqituvchimi:
            messages.warning(request, "O'qituvchi paneli hisobingiz administrator tomonidan tasdiqlangandan keyin ochiladi.")
        else:
            messages.error(request, "O'qituvchi paneli faqat o'qituvchilar uchun.")
        return redirect('accounts:kabinet')
    return ichki
