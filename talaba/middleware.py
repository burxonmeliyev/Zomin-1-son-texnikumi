from django.shortcuts import render
from django.utils.translation import gettext as _

from .yonalish import GURUH_YOQ, faol_yonalishlar, request_holati

# Talaba uchun yo'nalish bo'yicha yopiladigan bo'limlar (URL nomlar fazosi)
YOPIQ_BOLIMLAR = {'courses', 'talaba'}       # /dastur/, /mavzu/..., /talaba/...
KABINET = 'accounts:kabinet'                  # kabinet bosh sahifasi ham dastur ma'lumotlarini ko'rsatadi
# Yo'nalish tanlash va o'z yo'nalishi fanlari modulga bog'liq emas
ERKIN_SAHIFALAR = {'talaba:yonalish', 'talaba:fanlar', 'talaba:fan', 'talaba:fan_mavzu_organildi',
                   # O'quv dasturi daraxti: talabaga faqat o'z yo'nalishini ko'rsatadi (view ichida cheklanadi)
                   'courses:dastur', 'courses:dastur_yonalish', 'courses:dastur_fan'}


class YonalishNazoratiMiddleware:
    """
    Kirgan talaba o'ziga biriktirilmagan yo'nalish dasturiga kira olmaydi (talaba/yonalish.py).
    Profil, parol, chiqish, bosh sahifa, blog — ochiq qoladi.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        if match is None or match.view_name in ERKIN_SAHIFALAR:
            return None
        kabinet = match.view_name == KABINET
        if match.namespace not in YOPIQ_BOLIMLAR and not kabinet:
            return None
        holat = request_holati(request)
        if holat is None:
            return None
        if holat.ruxsat:
            return None
        if kabinet:
            # yo'nalishi yo'q talaba kabinetga kirganda avval uni tanlaydi
            if holat.sabab == GURUH_YOQ and faol_yonalishlar().exists():
                return render(request, 'talaba/yonalish.html',
                              {'profil': request.user.profil, 'yonalishlar': faol_yonalishlar()})
            # modul boshqa yo'nalishniki, lekin o'z yo'nalishida fanlar bor
            y = holat.yonalish
            if y and y.faol and y.kasb_fanlari.filter(faol=True).exists():
                from .views import fanlar
                return fanlar(request)
        return render(
            request, 'talaba/yonalish_yopiq.html',
            {'profil': request.user.profil, 'holat': holat},
            status=200 if kabinet else 403,
        )
