from django.urls import path

from . import views

app_name = 'courses'

urlpatterns = [
    path('dastur/', views.dastur, name='dastur'),
    path('dastur/natija/<int:raqami>/', views.natija, name='natija'),
    path('mavzu/<slug:slug>/', views.mavzu, name='mavzu'),
]
