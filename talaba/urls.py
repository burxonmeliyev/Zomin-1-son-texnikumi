from django.urls import path

from . import views

app_name = 'talaba'

urlpatterns = [
    path('yonalish/', views.yonalish_tanlash, name='yonalish'),
    path('fanlar/', views.fanlar, name='fanlar'),
    path('fan/<int:pk>/', views.fan, name='fan'),
    path('fan/<int:pk>/mavzu/<int:tartib>/organildi/', views.fan_mavzu_organildi, name='fan_mavzu_organildi'),
    path('mavzular/', views.mavzular, name='mavzular'),
    path('mavzu/<int:pk>/organildi/', views.mavzu_organildi, name='mavzu_organildi'),
    path('testlar/', views.testlar, name='testlar'),
    path('test/natija/<int:pk>/', views.test_natija, name='test_natija'),
    path('test/<slug:slug>/', views.test, name='test'),
    path('topshiriqlar/', views.topshiriqlar, name='topshiriqlar'),
    path('topshiriq/<int:pk>/', views.topshiriq, name='topshiriq'),
    path('javob/<int:pk>/fayl/', views.javob_fayli, name='javob_fayli'),
    path('baholarim/', views.baholarim, name='baholarim'),
]
