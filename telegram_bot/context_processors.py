from . import sozlama


def telegram(request):
    """Shablonlar uchun: kabinet menyusida «Telegramni ulash» faqat bot yoqilgan bo'lsa ko'rinadi."""
    return {'telegram_yoqilgan': sozlama.yoqilgan()}
