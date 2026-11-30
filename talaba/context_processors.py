from django.db import DatabaseError


def talaba_hisoblagichlari(request):
    """
    Menyudagi kichik hisoblagichlar:
      talaba_qaytarilgan   — talabaga qayta ishlash uchun qaytarilgan topshiriqlar
      tekshiruv_kutilmoqda — o'qituvchi tekshirishi kerak bo'lgan javoblar
    """
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {}
    from .models import TopshiriqJavobi
    H = TopshiriqJavobi.Holat
    profil = getattr(user, 'profil', None)
    try:
        if profil is not None and profil.talabami:
            return {'talaba_qaytarilgan': TopshiriqJavobi.objects.filter(user=user, holati=H.QAYTARILGAN).count()}
        if user.is_superuser or (profil is not None and profil.faol_oqituvchi):
            return {'tekshiruv_kutilmoqda': TopshiriqJavobi.objects.filter(holati=H.YUBORILGAN).count()}
    except DatabaseError:
        pass
    return {}
