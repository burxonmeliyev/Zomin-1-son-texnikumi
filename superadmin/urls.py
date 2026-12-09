from django.urls import path

from telegram_bot import panel_views as telegram_views

from . import views

app_name = 'superadmin'

urlpatterns = [
    path('', views.bosh, name='bosh'),
    path('qidiruv/', views.qidiruv, name='qidiruv'),
    path('jurnal/', views.jurnal, name='jurnal'),

    # Foydalanuvchilar
    path('foydalanuvchilar/', views.foydalanuvchilar, name='foydalanuvchilar'),
    path('foydalanuvchilar/yangi/', views.foydalanuvchi_forma, name='foydalanuvchi_yangi'),
    path('foydalanuvchilar/eksport/', views.foydalanuvchilar_eksport, name='foydalanuvchilar_eksport'),
    path('foydalanuvchilar/<int:pk>/', views.foydalanuvchi_forma, name='foydalanuvchi'),
    path('foydalanuvchilar/<int:pk>/parol/', views.foydalanuvchi_parol, name='foydalanuvchi_parol'),
    path('foydalanuvchilar/<int:pk>/ochirish/', views.foydalanuvchi_ochirish, name='foydalanuvchi_ochirish'),
    path('foydalanuvchilar/<int:pk>/<str:amal>/', views.foydalanuvchi_tezkor, name='foydalanuvchi_tezkor'),

    # O'quv kontenti
    path('modul/', views.modul_pasport, name='modul'),
    path('kontent/<slug:kalit>/', views.kontent_royxat, name='kontent'),
    path('kontent/<slug:kalit>/yangi/', views.kontent_forma, name='kontent_yangi'),
    path('kontent/<slug:kalit>/<int:pk>/', views.kontent_forma, name='kontent_tahrir'),
    path('kontent/<slug:kalit>/<int:pk>/ochirish/', views.kontent_ochirish, name='kontent_ochirish'),

    # Sayt
    path('sozlamalar/', views.sozlamalar, name='sozlamalar'),
    path('zaxira/', views.zaxira, name='zaxira'),
    path('telegram/', telegram_views.panel, name='telegram'),
]
