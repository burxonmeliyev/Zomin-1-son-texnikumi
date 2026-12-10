from django.utils.functional import SimpleLazyObject

from . import sozlama
from .models import TelegramHisob


def telegram(request):
    """
    Shablonlar uchun: kabinet menyusida «Telegramni ulash» faqat bot yoqilgan bo'lsa ko'rinadi;
    hisobi ulanmagan foydalanuvchiga kabinetda eslatma chiqadi.
    """
    yoqilgan = sozlama.yoqilgan()

    def ulanmagan():
        user = getattr(request, 'user', None)
        return bool(yoqilgan and user and user.is_authenticated
                    and not TelegramHisob.objects.filter(user=user).exists())

    return {'telegram_yoqilgan': yoqilgan, 'telegram_ulanmagan': SimpleLazyObject(ulanmagan)}
