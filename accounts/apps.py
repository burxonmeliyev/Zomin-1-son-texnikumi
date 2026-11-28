from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'
    verbose_name = "Foydalanuvchilar: talabalar va o'qituvchilar"

    def ready(self):
        from . import signals  # noqa: F401
