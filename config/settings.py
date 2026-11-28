"""
config loyihasi sozlamalari.

Zomin tumani 1-son texnikumi — raqamli ta'lim resursi (LMS).
"""

from pathlib import Path

# Loyiha ildiz papkasi: BASE_DIR / 'papka'
BASE_DIR = Path(__file__).resolve().parent.parent


# --- Xavfsizlik -------------------------------------------------------------
# DIQQAT: haqiqiy serverga qo'yishdan oldin kalitni almashtiring.
SECRET_KEY = 'django-insecure-&u6et@&q5z-zapjr4qyw6$&@nx%4r5wo&jyqx@do3_yf&fgp73'

DEBUG = True

# DEBUG rejimida telefon orqali (bir Wi-Fi tarmog'ida) tekshirish uchun barcha
# hostlarga ruxsat beriladi. Ishlab chiqarishda aniq domenlarni yozing.
ALLOWED_HOSTS = ['*'] if DEBUG else ['127.0.0.1', 'localhost']


# --- Ilovalar ---------------------------------------------------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Loyiha ilovalari
    'core.apps.CoreConfig',
    'courses.apps.CoursesConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.template.context_processors.media',
                'django.template.context_processors.static',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # Sayt ma'lumotlari barcha sahifalarga
                'core.context_processors.sayt_malumoti',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# --- Ma'lumotlar bazasi -----------------------------------------------------
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}


# --- Parol tekshiruvi -------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# --- Til va vaqt ------------------------------------------------------------
LANGUAGE_CODE = 'uz'

TIME_ZONE = 'Asia/Tashkent'

USE_I18N = True

USE_TZ = True


# --- Statik fayllar (CSS, JS, shriftlar) ------------------------------------
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'      # collectstatic uchun


# --- Media fayllar (yuklangan rasmlar) --------------------------------------
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'


DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
