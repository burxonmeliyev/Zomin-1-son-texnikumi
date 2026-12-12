from django.urls import path

from . import fan_views, resurs_views, views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('fan/<int:pk>/panel/', views.fan_panel_api, name='fan_panel'),
    # Fan sahifalari (barcha fanlar uchun bir xil; slug fan nomidan yasaladi)
    path('fan/<slug:slug>/', fan_views.fan_sahifa, name='fan'),
    path('fan/<slug:slug>/natija/<int:raqam>/', fan_views.fan_natija, name='fan_natija'),
    path('fan/<slug:slug>/mavzu/<int:tartib>/', fan_views.fan_mavzu, name='fan_mavzu'),
    path('fan/<slug:slug>/mavzu/<int:tartib>/<slug:bolim>/', fan_views.fan_mavzu_bolim, name='fan_mavzu_bolim'),
    path('resurslar/', resurs_views.resurslar, name='resurslar'),
    path('resurslar/yonalish/<int:pk>/', resurs_views.yonalish, name='resurs_yonalish'),
    path('resurslar/fan/<int:pk>/', resurs_views.fan, name='resurs_fan'),
    path('resurslar/fan/<int:pk>/natija/<int:raqam>/', resurs_views.natija, name='resurs_natija'),
    path('resurslar/fan/<int:pk>/indikator/<str:kalit>/', resurs_views.indikator, name='resurs_indikator'),
    path('blog/', views.blog_royxat, name='blog'),
    path('blog/<slug:slug>/', views.blog_post, name='blog_post'),
]
