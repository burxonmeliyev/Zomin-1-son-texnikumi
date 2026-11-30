from django.apps import AppConfig


class TalabaConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'talaba'
    verbose_name = "Talaba faoliyati: o'zlashtirish, testlar, topshiriqlar"

    def ready(self):
        from . import signals  # noqa: F401  (javob fayllarini tozalash)
