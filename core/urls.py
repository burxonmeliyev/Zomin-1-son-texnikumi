from django.urls import path

from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('yonalish/<slug:slug>/', views.yonalish, name='yonalish'),
    path('yonalish/<slug:slug>/fan/', views.yonalish_fani, name='yonalish_fani'),
    path('rasm-manbalari/', views.rasm_manbalari, name='rasm_manbalari'),
    path('blog/', views.blog_royxat, name='blog'),
    path('blog/<slug:slug>/', views.blog_post, name='blog_post'),
]
