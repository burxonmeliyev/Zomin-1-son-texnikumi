"""
O'qituvchining yo'nalishlari. O'qituvchi faqat o'ziga biriktirilgan yo'nalishlarning fanlarini boshqaradi
(biriktirish: super admin → Yo'nalishlar → «O'qituvchilar»). Super admin hammasini boshqaradi.
"""

from django.shortcuts import get_object_or_404

from akademik.models import Yonalish
from core.models import KasbFani

SESSIYA_KALITI = 'oqituvchi_yonalish'


def yonalishlari(user):
    if user.is_superuser:
        return Yonalish.objects.all()
    return Yonalish.objects.filter(oqituvchilar=user, faol=True)


def tanlangan(request):
    """Sessiyada tanlangan yo'nalish (hali ham biriktirilgan bo'lsa) yoki None."""
    pk = request.session.get(SESSIYA_KALITI)
    return yonalishlari(request.user).filter(pk=pk).first() if pk else None


def ruxsat_fanlar(user):
    """Foydalanuvchi boshqara oladigan fanlar."""
    if user.is_superuser:
        return KasbFani.objects.all()
    return KasbFani.objects.filter(yonalish__in=yonalishlari(user))


def fan_yoki_404(request, pk):
    return get_object_or_404(ruxsat_fanlar(request.user), pk=pk)
