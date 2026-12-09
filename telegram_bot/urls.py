from django.urls import path

from . import views

app_name = 'telegram_bot'

urlpatterns = [
    # Maxfiy yo'l qismi .env dagi TELEGRAM_WEBHOOK_PATH bilan view ichida solishtiriladi
    path('telegram/webhook/<str:yol>/', views.webhook, name='webhook'),
    path('kabinet/telegram/', views.ulash, name='ulash'),
]
