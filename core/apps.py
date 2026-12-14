# =============================================================================
#  Raqamli ta'lim resursi — LMS platforma
#  © 2026-2027 Ostonoqulov O'rol Alisher o'g'li (muallif)
#  © 2026-2027 Meliyev Burxon Ilxomovich (dasturchi)
#  Zomin tumani 1-son texnikumi. Barcha huquqlar himoyalangan.
#  Mualliflik ma'lumotlarini o'zgartirish taqiqlanadi. Litsenziya: LICENSE fayli.
#  Watermark: ZMN-1STX-LMS-OOA-MBI-2027
# =============================================================================
import logging

from django.apps import AppConfig

# Mualliflik yashirin belgisi (watermark). Bu qiymat settings.MUALLIFLIK bilan
# mos kelishi SHART. Mos kelmasa — mualliflik ma'lumoti ruxsatsiz o'zgartirilgan
# degani; dastur ishlaydi, lekin jurnalga (logs/) ogohlantirish yoziladi.
_WATERMARK = "ZMN-1STX-LMS-OOA-MBI-2027"
_MUALLIF = "Ostonoqulov O'rol Alisher o'g'li"
_DASTURCHI = "Meliyev Burxon Ilxomovich"


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
    verbose_name = "Asosiy sozlamalar"

    def ready(self):
        """Ishga tushganda mualliflik butunligini tekshiradi (buzmaydi, faqat ogohlantiradi)."""
        from django.conf import settings

        log = logging.getLogger('mualliflik')
        m = getattr(settings, 'MUALLIFLIK', {})
        buzilgan = (
            m.get('belgi') != _WATERMARK
            or m.get('muallif') != _MUALLIF
            or m.get('dasturchi') != _DASTURCHI
        )
        if buzilgan:
            log.warning(
                "MUALLIFLIK OGOHLANTIRISHI: mualliflik ma'lumoti o'zgartirilgan. "
                "Asl muallif: %s, dasturchi: %s, watermark: %s. "
                "Bu loyiha mualliflik huquqi bilan himoyalangan (LICENSE).",
                _MUALLIF, _DASTURCHI, _WATERMARK,
            )
