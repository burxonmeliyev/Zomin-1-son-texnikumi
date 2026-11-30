from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from accounts.permissions import profil_olish


def talaba_kerak(view):
    """Faqat talaba roli uchun (o'qituvchi o'z paneliga yo'naltiriladi)."""
    @login_required
    @wraps(view)
    def ichki(request, *args, **kwargs):
        profil = profil_olish(request.user)
        if profil.talabami:
            request.profil = profil
            return view(request, *args, **kwargs)
        messages.info(request, "Bu bo'lim talabalar uchun. O'qituvchilar talabalar natijalarini o'qituvchi panelida ko'radi.")
        if request.user.is_superuser or profil.faol_oqituvchi:
            return redirect('panel:talabalar')
        return redirect('accounts:kabinet')
    return ichki


def talabami(user):
    """Shablon/view ichida tez tekshirish (profil yaratmaydi)."""
    if not user.is_authenticated:
        return False
    profil = getattr(user, 'profil', None)
    return bool(profil and profil.talabami)
