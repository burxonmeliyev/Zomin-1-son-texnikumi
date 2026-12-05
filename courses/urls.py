from django.urls import path

from . import views

app_name = 'courses'

urlpatterns = [
    path('dastur/', views.dastur, name='dastur'),
    path('dastur/natija/<int:raqami>/', views.natija, name='natija'),
    path('mavzu/<slug:slug>/', views.mavzu, name='mavzu'),
    path('mavzu/<slug:slug>/<slug:bolim>/', views.mavzu_bolim, name='mavzu_bolim'),
    path('glossariy/', views.glossariy, name='glossariy'),
    path('media-kutubxona/', views.media_kutubxona, name='media'),
    path('qidiruv/', views.qidiruv, name='qidiruv'),
]
