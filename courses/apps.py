from django.apps import AppConfig


class CoursesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'courses'
    verbose_name = "Fan dasturi: mavzular va materiallar"

    def ready(self):
        from . import signals  # noqa: F401  (fayllarni tozalash signallari)
