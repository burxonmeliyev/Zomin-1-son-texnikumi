from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _

from .yonalish import GURUH_YOQ, faol_yonalishlar, request_holati

# Talaba uchun yo'nalish bo'yicha yopiladigan bo'limlar (URL nomlar fazosi)
YOPIQ_BOLIMLAR = {'courses', 'talaba'}       # /dastur/, /mavzu/..., /talaba/...
KABINET = 'accounts:kabinet'                  # kabinet bosh sahifasi ham dastur ma'lumotlarini ko'rsatadi
# Yo'nalish tanlash va o'z yo'nalishi fanlari modulga bog'liq emas
ERKIN_SAHIFALAR = {'talaba:yonalish', 'talaba:fanlar', 'talaba:fan', 'talaba:fan_mavzu_organildi'}
FAN_MAVZULARI = {'core:fan_mavzu', 'core:fan_mavzu_bolim'}


class YonalishNazoratiMiddleware:
    """
    Kirgan talaba o'ziga biriktirilmagan yo'nalish dasturiga kira olmaydi (talaba/yonalish.py)
    va darslarni faqat ketma-ket ochadi (talaba/ketma_ketlik.py).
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
        if match.view_name in FAN_MAVZULARI:
            return self._fan_mavzusi(request, view_kwargs)
        kabinet = match.view_name == KABINET
        if match.namespace not in YOPIQ_BOLIMLAR and not kabinet:
            return None
        holat = request_holati(request)
        if holat is None:
            return None
        if holat.ruxsat:
            return self._modul_mavzusi(request, match.view_name, view_kwargs)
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

    # --- Ketma-ket o'qish ---------------------------------------------------
    def _modul_mavzusi(self, request, view_name, kw):
        """Modulli fan: oldingi mavzular o'rganilmaguncha mavzu, testi va topshirig'i yopiq."""
        from core.fan_xizmat import modul_fani
        from courses.models import AmaliyMashq, Mavzu

        from .ketma_ketlik import ochiq_modul_mavzulari

        if view_name in ('courses:mavzu', 'courses:mavzu_bolim', 'talaba:test'):
            mavzu_id = Mavzu.objects.filter(slug=kw.get('slug')).values_list('pk', flat=True).first()
        elif view_name == 'talaba:mavzu_organildi':
            mavzu_id = Mavzu.objects.filter(pk=kw.get('pk')).values_list('pk', flat=True).first()
        elif view_name == 'talaba:topshiriq':
            mavzu_id = AmaliyMashq.objects.filter(pk=kw.get('pk')).values_list('mavzu_id', flat=True).first()
        else:
            return None
        if mavzu_id is None or mavzu_id in ochiq_modul_mavzulari(request.user):
            return None
        fan = modul_fani()
        yonalish = request_holati(request).yonalish
        if fan and yonalish and fan.yonalish_id == yonalish.pk:
            return self._yopiq(request, 'talaba:fan', fan.pk)
        return self._yopiq(request, 'talaba:mavzular')

    def _fan_mavzusi(self, request, kw):
        from core.fan_xizmat import fan_malumoti, fan_topish

        from .ketma_ketlik import mavzu_qadami

        if request_holati(request) is None:      # mehmon, o'qituvchi, admin
            return None
        fan = fan_topish(kw.get('slug'))
        if fan is None or fan.modul_ulangan:     # modulli fan courses sahifalarida tekshiriladi
            return None
        qadam = mavzu_qadami(request.user, fan, fan_malumoti(fan, kw.get('slug')), kw.get('tartib'))
        if qadam is None or qadam['ochiq']:
            return None
        return self._yopiq(request, 'talaba:fan', fan.pk)

    def _yopiq(self, request, *manzil):
        messages.warning(request, _("Bu dars hali yopiq. Avval oldingi darsni o'qib, «O'rgandim» tugmasini bosing."))
        return redirect(*manzil)
