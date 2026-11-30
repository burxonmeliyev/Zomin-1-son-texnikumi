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


# --- Sayt dasturchisi ------------------------------------------------------
# Qidiruv tizimlari uchun (meta teglar va schema.org JSON-LD) va saytda ko'rinadigan ism.
DASTURCHI_SEO = "Meliyev Burxon Ilxomovich"
DASTURCHI = "Burxon Meliyev Ilxomovich"


# --- Ilovalar ---------------------------------------------------------------
INSTALLED_APPS = [
    # Django admin ishlatilmaydi — saytni to'liq boshqarish: /superadmin/ (superadmin ilovasi)
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Loyiha ilovalari
    'core.apps.CoreConfig',
    'courses.apps.CoursesConfig',
    'accounts.apps.AccountsConfig',
    'panel.apps.PanelConfig',
    'talaba.apps.TalabaConfig',
    'superadmin.apps.SuperadminConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'core.middleware.TilMiddleware',        # til: ?til= / cookie / o'zbekcha (Accept-Language'siz)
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
                'django.template.context_processors.i18n',
                'django.template.context_processors.media',
                'django.template.context_processors.static',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # Sayt ma'lumotlari barcha sahifalarga
                'core.context_processors.sayt_malumoti',
                # Talaba / o'qituvchi menyusidagi hisoblagichlar
                'talaba.context_processors.talaba_hisoblagichlari',
                # Super admin / admin ruxsatlari (sa_ruxsat, sa_panel, sa_admin)
                'superadmin.context_processors.admin_huquqlari',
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

# Sayt tillari: navbardagi til tanlagich (tanlov cookie'da saqlanadi).
# Tarjimalar: locale/<til>/LC_MESSAGES/django.po -> `python manage.py tarjima_kompilyatsiya`
LANGUAGES = [
    ('uz', "O'zbekcha"),
    ('ru', 'Русский'),
    ('en', 'English'),
]
LOCALE_PATHS = [BASE_DIR / 'locale']
LANGUAGE_COOKIE_NAME = 'til'
LANGUAGE_COOKIE_AGE = 60 * 60 * 24 * 365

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


# O'qituvchilarni avtomatik tasdiqlash va ro'yxatdan o'tishni yoqish/o'chirish:
# Super admin panel → Sayt sozlamalari → "Tizim" (bazada saqlanadi).

# --- Kirish / chiqish -------------------------------------------------------
LOGIN_URL = 'accounts:kirish'
LOGIN_REDIRECT_URL = 'accounts:kabinet'
LOGOUT_REDIRECT_URL = 'core:home'

# Sessiya: brauzer yopilganda ham 2 hafta saqlanadi
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False

# Xabarlar (messages) uchun Bootstrap klasslari
from django.contrib.messages import constants as message_constants  # noqa: E402

MESSAGE_TAGS = {
    message_constants.DEBUG: 'secondary',
    message_constants.INFO: 'info',
    message_constants.SUCCESS: 'success',
    message_constants.WARNING: 'warning',
    message_constants.ERROR: 'danger',
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
