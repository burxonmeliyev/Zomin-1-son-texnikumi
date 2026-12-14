# =============================================================================
#  Raqamli ta'lim resursi — LMS platforma
#  © 2026-2027 Ostonoqulov O'rol Alisher o'g'li (muallif)
#  © 2026-2027 Meliyev Burxon Ilxomovich (dasturchi)
#  Zomin tumani 1-son texnikumi. Barcha huquqlar himoyalangan.
#  Mualliflik ma'lumotlarini o'zgartirish taqiqlanadi. Litsenziya: LICENSE fayli.
#  Watermark: ZMN-1STX-LMS-OOA-MBI-2027
# =============================================================================
"""config loyihasining URL manzillari."""

from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from django.views.static import serve

from django.contrib.sitemaps.views import sitemap

from core import views as core_views
from core.sitemaps import SITEMAPS

urlpatterns = [
    path('robots.txt', core_views.robots_txt, name='robots'),
    path('sitemap.xml', sitemap, {'sitemaps': SITEMAPS}, name='sitemap'),
    path('til/', include('django.conf.urls.i18n')),       # til almashtirish: POST /til/setlang/
    path('', include('core.urls')),
    path('', include('accounts.urls')),
    path('', include('courses.urls')),
    path('oqituvchi/', include('panel.urls')),
    path('talaba/', include('talaba.urls')),
    path('superadmin/', include('superadmin.urls')),
    path('', include('telegram_bot.urls')),            # Telegram webhook + kabinetda bog'lash

    # Django admin ishlatilmaydi: /admin/... (va "/dastur/admin" kabi manzillar) -> super admin paneli
    re_path(r'^(?:.+/)?admin(?:/.*)?$', RedirectView.as_view(pattern_name='superadmin:bosh', permanent=False)),
]

if settings.DEBUG:
    # DEBUG rejimida yuklangan rasmlarni ochish
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    # 404 sahifasini DEBUG rejimida ko'rish uchun: /404/
    urlpatterns += [path('404/', core_views.sahifa_topilmadi, name='404_preview')]

else:
    # Hostingda alohida veb-server (nginx) bo'lmasa, statik va yuklangan fayllarni Django beradi.
    # Ro'yxat boshida: pastdagi "admin" shabloni fayl yo'llarini ushlab qolmasin.
    urlpatterns[:0] = [
        re_path(r'^static/(?P<path>.*)$', serve, {'document_root': settings.STATIC_ROOT}),
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]

# DEBUG = False bo'lganda ishlaydigan xato sahifalari
handler400 = 'core.views.notogri_sorov'
handler403 = 'core.views.ruxsat_yoq'
handler404 = 'core.views.sahifa_topilmadi'
handler500 = 'core.views.server_xatosi'
