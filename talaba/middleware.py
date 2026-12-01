from django.shortcuts import render

from .yonalish import request_holati

# Talaba uchun yo'nalish bo'yicha yopiladigan bo'limlar (URL nomlar fazosi)
YOPIQ_BOLIMLAR = {'courses', 'talaba'}       # /dastur/, /mavzu/..., /talaba/...
KABINET = 'accounts:kabinet'                  # kabinet bosh sahifasi ham dastur ma'lumotlarini ko'rsatadi


class YonalishNazoratiMiddleware:
    """
    Kirgan talaba o'ziga biriktirilmagan yo'nalish dasturiga kira olmaydi
    (batafsil: talaba/yonalish.py). Profil, parol, chiqish, bosh sahifa, blog — ochiq qoladi.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        if match is None:
            return None
        kabinet = match.view_name == KABINET
        if match.namespace not in YOPIQ_BOLIMLAR and not kabinet:
            return None
        holat = request_holati(request)
        if holat is None or holat.ruxsat:
            return None
        return render(
            request, 'talaba/yonalish_yopiq.html',
            {'profil': request.user.profil, 'holat': holat},
            status=200 if kabinet else 403,
        )
