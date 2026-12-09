from django.apps import AppConfig


class TelegramBotConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'telegram_bot'
    verbose_name = "Telegram bot: ma'lumot va bildirishnomalar"

    def ready(self):
        from . import signals  # noqa: F401  (bildirishnoma signallari; token yo'q bo'lsa jim)
