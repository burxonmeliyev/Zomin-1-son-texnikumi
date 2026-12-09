from django.urls import path

from . import fan_views, views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('fan/<int:pk>/panel/', views.fan_panel_api, name='fan_panel'),
    # Fan sahifalari (barcha fanlar uchun bir xil; slug fan nomidan yasaladi)
    path('fan/<slug:slug>/', fan_views.fan_sahifa, name='fan'),
    path('fan/<slug:slug>/natija/<int:raqam>/', fan_views.fan_natija, name='fan_natija'),
    path('fan/<slug:slug>/mavzu/<int:tartib>/', fan_views.fan_mavzu, name='fan_mavzu'),
    path('fan/<slug:slug>/mavzu/<int:tartib>/<slug:bolim>/', fan_views.fan_mavzu_bolim, name='fan_mavzu_bolim'),
    path('blog/', views.blog_royxat, name='blog'),
    path('blog/<slug:slug>/', views.blog_post, name='blog_post'),
]
