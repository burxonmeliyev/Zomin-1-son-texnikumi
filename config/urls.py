"""config loyihasining URL manzillari."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core import views as core_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
    path('', include('accounts.urls')),
    path('', include('courses.urls')),
]

if settings.DEBUG:
    # DEBUG rejimida yuklangan rasmlarni ochish
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    # 404 sahifasini DEBUG rejimida ko'rish uchun: /404/
    urlpatterns += [path('404/', core_views.sahifa_topilmadi, name='404_preview')]

# DEBUG = False bo'lganda ishlaydigan 404 sahifa
handler404 = 'core.views.sahifa_topilmadi'
