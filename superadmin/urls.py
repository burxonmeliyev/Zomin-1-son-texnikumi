from django.urls import path

from . import views

app_name = 'superadmin'

urlpatterns = [
    path('', views.bosh, name='bosh'),
    path('foydalanuvchilar/', views.foydalanuvchilar, name='foydalanuvchilar'),
    path('foydalanuvchilar/yangi/', views.foydalanuvchi_forma, name='foydalanuvchi_yangi'),
    path('foydalanuvchilar/<int:pk>/', views.foydalanuvchi_forma, name='foydalanuvchi'),
    path('foydalanuvchilar/<int:pk>/parol/', views.foydalanuvchi_parol, name='foydalanuvchi_parol'),
    path('foydalanuvchilar/<int:pk>/ochirish/', views.foydalanuvchi_ochirish, name='foydalanuvchi_ochirish'),
    path('foydalanuvchilar/<int:pk>/<str:amal>/', views.foydalanuvchi_tezkor, name='foydalanuvchi_tezkor'),
    path('sozlamalar/', views.sozlamalar, name='sozlamalar'),
    path('zaxira/', views.zaxira, name='zaxira'),
]
