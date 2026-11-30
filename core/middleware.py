from django.conf import settings
from django.middleware.locale import LocaleMiddleware
from django.utils import translation


class TilMiddleware(LocaleMiddleware):
    """
    Sayt tili: `?til=en` parametri -> «til» cookie'si (navbardagi tanlov) -> o'zbekcha.
    Brauzerning Accept-Language sarlavhasi hisobga olinmaydi: sayt doim o'zbekcha ochiladi,
    til faqat foydalanuvchi tanlaganda o'zgaradi. `?til=` havolalari qidiruv tizimlari
    har bir til versiyasini alohida indekslashi uchun (hreflang).
    """

    def process_request(self, request):
        tillar = {kod for kod, _ in settings.LANGUAGES}
        kod = request.GET.get('til') or request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        if kod not in tillar:
            kod = settings.LANGUAGE_CODE
        translation.activate(kod)
        request.LANGUAGE_CODE = translation.get_language()

    def process_response(self, request, response):
        response.headers.setdefault('Content-Language', translation.get_language())
        return response
