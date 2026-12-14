#!/usr/bin/env python
# =============================================================================
#  Raqamli ta'lim resursi — LMS platforma
#  © 2026-2027 Ostonoqulov O'rol Alisher o'g'li (muallif)
#  © 2026-2027 Meliyev Burxon Ilxomovich (dasturchi)
#  Zomin tumani 1-son texnikumi. Barcha huquqlar himoyalangan.
#  Mualliflik ma'lumotlarini o'zgartirish taqiqlanadi. Litsenziya: LICENSE fayli.
#  Watermark: ZMN-1STX-LMS-OOA-MBI-2027
# =============================================================================
"""Django's command-line utility for administrative tasks."""
import os
import sys


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
