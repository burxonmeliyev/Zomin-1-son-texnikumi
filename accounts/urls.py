from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('kirish/', views.KirishView.as_view(), name='kirish'),
    path('chiqish/', views.ChiqishView.as_view(), name='chiqish'),
    path('royxatdan-otish/', views.royxatdan_otish, name='royxat'),
    path('kabinet/', views.kabinet, name='kabinet'),
    path('kabinet/profil/', views.profil_tahrirlash, name='profil'),
    path('kabinet/parol/', views.parol_almashtirish, name='parol'),
]
