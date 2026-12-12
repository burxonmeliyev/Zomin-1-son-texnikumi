from django.urls import path

from . import views

app_name = 'courses'

urlpatterns = [
    path('dastur/', views.dastur, name='dastur'),
    path('dastur/yonalish/<int:pk>/', views.dastur_yonalish, name='dastur_yonalish'),
    path('dastur/fan/<int:pk>/', views.dastur_fan, name='dastur_fan'),
    path('dastur/natija/<int:raqami>/', views.natija, name='natija'),
    path('mavzu/<slug:slug>/', views.mavzu, name='mavzu'),
    path('mavzu/<slug:slug>/<slug:bolim>/', views.mavzu_bolim, name='mavzu_bolim'),
    path('qidiruv/', views.qidiruv, name='qidiruv'),
]
