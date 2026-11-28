"""Bosh sahifa va admin panel uchun umumiy hisobot."""

from .models import Material, Mavzu


def tayyorlik_hisoboti():
    mavzular = list(Mavzu.objects.prefetch_related('materiallar'))
    jami = len(mavzular)
    tayyor = sum(1 for m in mavzular if m.holati == Mavzu.Holat.TAYYOR)
    return {
        'jami': jami,
        'tayyor': tayyor,
        'qoralama': jami - tayyor,
        'tayyorlik_foizi': round(tayyor * 100 / jami) if jami else 0,
        'umumiy_toliqlik': round(sum(m.toliqlik_foizi for m in mavzular) / jami) if jami else 0,
        'jami_soat': sum(m.soat_hajmi for m in mavzular),
        'materiallar': Material.objects.count(),
        'videolar': Material.objects.filter(turi=Material.Turi.VIDEO).count(),
    }
