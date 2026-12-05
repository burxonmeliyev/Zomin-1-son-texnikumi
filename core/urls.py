from django.urls import path

from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('blog/', views.blog_royxat, name='blog'),
    path('blog/<slug:slug>/', views.blog_post, name='blog_post'),
]
