# =============================================================================
#  Raqamli ta'lim resursi — LMS platforma
#  © 2026-2027 Ostonoqulov O'rol Alisher o'g'li (muallif)
#  © 2026-2027 Meliyev Burxon Ilxomovich (dasturchi)
#  Zomin tumani 1-son texnikumi. Barcha huquqlar himoyalangan.
#  Mualliflik ma'lumotlarini o'zgartirish taqiqlanadi. Litsenziya: LICENSE fayli.
#  Watermark: ZMN-1STX-LMS-OOA-MBI-2027
# =============================================================================
"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()
