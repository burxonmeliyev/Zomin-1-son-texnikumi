# =============================================================================
#  Raqamli ta'lim resursi — LMS platforma
#  © 2026-2027 Ostonoqulov O'rol Alisher o'g'li (muallif)
#  © 2026-2027 Meliyev Burxon Ilxomovich (dasturchi)
#  Zomin tumani 1-son texnikumi. Barcha huquqlar himoyalangan.
#  Mualliflik ma'lumotlarini o'zgartirish taqiqlanadi. Litsenziya: LICENSE fayli.
#  Watermark: ZMN-1STX-LMS-OOA-MBI-2027
# =============================================================================
"""
config loyihasi sozlamalari.

Zomin tumani 1-son texnikumi — raqamli ta'lim resursi (LMS).
"""

import os
import secrets
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

# Loyiha ildiz papkasi: BASE_DIR / 'papka'
BASE_DIR = Path(__file__).resolve().parent.parent


# --- Muhit o'zgaruvchilari (.env) -------------------------------------------
# Serverdagi sozlamalar kodda emas, muhitda saqlanadi. Namuna: .env.example
def _env_yukla(fayl):
    if not fayl.exists():
        return
    for qator in fayl.read_text(encoding='utf-8').splitlines():
        qator = qator.strip()
        if qator and not qator.startswith('#') and '=' in qator:
            kalit, qiymat = qator.split('=', 1)
            os.environ.setdefault(kalit.strip(), qiymat.strip().strip('"').strip("'"))


_env_yukla(BASE_DIR / '.env')


def env(nom, standart=''):
    return os.environ.get(nom, standart)


def env_bool(nom, standart=False):
    return env(nom, '1' if standart else '0').strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(nom, standart=''):
    return [x.strip() for x in env(nom, standart).split(',') if x.strip()]


# --- Xavfsizlik -------------------------------------------------------------
# DEBUG faqat .env da DJANGO_DEBUG=1 bo'lsa yoqiladi (standart — o'chiq, ya'ni xavfsiz).
DEBUG = env_bool('DJANGO_DEBUG', False)


def _maxfiy_kalit():
    """DJANGO_SECRET_KEY -> .secret_key fayli (birinchi ishga tushishda yaratiladi, git'ga tushmaydi)."""
    kalit = env('DJANGO_SECRET_KEY')
    if kalit:
        return kalit
    fayl = BASE_DIR / '.secret_key'
    if fayl.exists():
        return fayl.read_text(encoding='utf-8').strip()
    kalit = secrets.token_urlsafe(64)
    try:
        fayl.write_text(kalit, encoding='utf-8')
        os.chmod(fayl, 0o600)
    except OSError as e:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY o'rnatilmagan va .secret_key yozib bo'lmadi.") from e
    return kalit


SECRET_KEY = _maxfiy_kalit()
if not DEBUG and (len(SECRET_KEY) < 50 or SECRET_KEY.startswith('django-insecure')):
    raise ImproperlyConfigured("Ishlab chiqarish uchun kuchli DJANGO_SECRET_KEY kerak (50+ belgi).")

# DEBUG rejimida telefon orqali (bir Wi-Fi tarmog'ida) tekshirish uchun barcha hostlarga ruxsat.
# Serverda: DJANGO_ALLOWED_HOSTS=texnikum.uz,www.texnikum.uz
ALLOWED_HOSTS = ['*'] if DEBUG else env_list('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost')
# HTTPS orqali POST formalar uchun: https://texnikum.uz,https://www.texnikum.uz
CSRF_TRUSTED_ORIGINS = env_list('DJANGO_CSRF_TRUSTED_ORIGINS')


# --- Sayt dasturchisi ------------------------------------------------------
# Qidiruv tizimlari uchun (meta teglar va schema.org JSON-LD) va saytda ko'rinadigan ism.
DASTURCHI_SEO = "Meliyev Burxon Ilxomovich"
DASTURCHI = "Burxon Meliyev Ilxomovich"


# --- Mualliflik huquqi (DIQQAT: bu qiymatlarni o'zgartirish taqiqlanadi) -----
# Bu qatorlar admin paneldan EMAS, faqat shu kod faylidan o'qiladi. Saytning
# footer qismida va "Muallif haqida" bo'limida doimiy ko'rinadi. Ularni
# o'zgartirish yoki o'chirish loyiha mualliflik huquqini buzadi (O'zbekiston
# Respublikasi "Mualliflik huquqi va turdosh huquqlar to'g'risida"gi qonuni).
# Yashirin belgi (watermark) — o'zlashtirishni isbotlash uchun, o'chirmang:
MUALLIFLIK = {
    'muallif': "Ostonoqulov O'rol Alisher o'g'li",
    'dasturchi': "Meliyev Burxon Ilxomovich",
    'muassasa': "Zomin tumani 1-son texnikumi",
    'yil': 2027,
    'belgi': "ZMN-1STX-LMS-OOA-MBI-2027",   # noyob identifikator (watermark)
}


# --- Ilovalar ---------------------------------------------------------------
INSTALLED_APPS = [
    # Django admin ishlatilmaydi — saytni to'liq boshqarish: /superadmin/ (superadmin ilovasi)
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',

    # Loyiha ilovalari
    'core.apps.CoreConfig',
    'courses.apps.CoursesConfig',
    'accounts.apps.AccountsConfig',
    'panel.apps.PanelConfig',
    'talaba.apps.TalabaConfig',
    'superadmin.apps.SuperadminConfig',
    'akademik.apps.AkademikConfig',
    'telegram_bot.apps.TelegramBotConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'core.xavfsizlik.XavfsizlikSarlavhalariMiddleware',   # CSP (nonce), Permissions-Policy, media sandbox
    'django.contrib.sessions.middleware.SessionMiddleware',
    'core.middleware.TilMiddleware',        # til: ?til= / cookie / o'zbekcha (Accept-Language'siz)
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'talaba.middleware.YonalishNazoratiMiddleware',   # talaba faqat o'z yo'nalishi dasturiga kiradi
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
                # Telegram bot yoqilganmi (kabinet menyusi uchun)
                'telegram_bot.context_processors.telegram',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# --- Ma'lumotlar bazasi -----------------------------------------------------
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        # Serverda baza veb-ildizdan tashqarida bo'lishi mumkin: DJANGO_DB_PATH=/var/lib/texnikum/db.sqlite3
        'NAME': env('DJANGO_DB_PATH') or BASE_DIR / 'db.sqlite3',
        'OPTIONS': {
            'timeout': 20,    # bir vaqtda yozishda "database is locked" o'rniga kutish
            'init_command': 'PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;',
        },
    }
}


# --- Parol tekshiruvi -------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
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
MEDIA_ROOT = Path(env('DJANGO_MEDIA_ROOT') or BASE_DIR / 'media')   # serverda: doimiy disk (volume)


# O'qituvchilarni avtomatik tasdiqlash va ro'yxatdan o'tishni yoqish/o'chirish:
# Super admin panel → Sayt sozlamalari → "Tizim" (bazada saqlanadi).

# --- Kirish / chiqish -------------------------------------------------------
LOGIN_URL = 'accounts:kirish'
LOGIN_REDIRECT_URL = 'accounts:kabinet'
LOGOUT_REDIRECT_URL = 'core:home'

# Sessiya: brauzer yopilganda ham 2 hafta saqlanadi
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_HTTPONLY = False        # JS (panel) CSRF tokenni o'qiy olishi uchun
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_FAILURE_VIEW = 'core.views.csrf_xato'
LANGUAGE_COOKIE_HTTPONLY = True
LANGUAGE_COOKIE_SAMESITE = 'Lax'


# ==========================================================================
# Xavfsizlik sarlavhalari va HTTPS
# ==========================================================================
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'           # sahifalar hech qayerda iframe'ga olinmaydi (clickjacking); /media/ — SAMEORIGIN

if not DEBUG:
    # Server HTTPS bilan ishlaydi (nginx/proxy ortida bo'lsa DJANGO_BEHIND_PROXY=1)
    if env_bool('DJANGO_BEHIND_PROXY', False):
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = env_bool('DJANGO_SSL_REDIRECT', True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    LANGUAGE_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(env('DJANGO_HSTS_SECONDS', str(60 * 60 * 24 * 365)))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool('DJANGO_HSTS_SUBDOMAINS', True)
    SECURE_HSTS_PRELOAD = env_bool('DJANGO_HSTS_PRELOAD', False)

# Fayl yuklash: katta so'rovlar xotirada emas, vaqtinchalik faylda; huquqlar cheklangan
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024        # formadagi oddiy maydonlar (fayllarsiz)
DATA_UPLOAD_MAX_NUMBER_FIELDS = 2000
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_PERMISSIONS = 0o640
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o750

# Kirishni cheklash (brute-force himoyasi): core/xavfsizlik.py
XAVFSIZLIK = {
    'LOGIN_URINISH': 5,            # bitta login + IP uchun xato urinishlar
    'LOGIN_IP_URINISH': 20,        # bitta IP dan barcha loginlar bo'yicha
    'LOGIN_BLOK_SONIYA': 15 * 60,  # bloklash muddati
    'ROYXAT_IP_SOAT': 5,           # bitta IP dan soatiga nechta yangi hisob
    # Proksi (nginx) ortida haqiqiy IP X-Forwarded-For dan olinadi — faqat ishonchli proksi bo'lsa!
    'PROXY_ISHONCHLI': env_bool('DJANGO_BEHIND_PROXY', False),
}

# Bir nechta jarayon (gunicorn worker) urinishlar sonini bo'lishishi uchun fayl kesh
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
        'LOCATION': BASE_DIR / '.cache',
        'TIMEOUT': 60 * 60,
        'OPTIONS': {'MAX_ENTRIES': 5000},
    }
}

# Xavfsizlik jurnali: logs/xavfsizlik.log (muvaffaqiyatsiz kirishlar, bloklar, CSRF, server xatolari)
(BASE_DIR / 'logs').mkdir(exist_ok=True)
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'oddiy': {'format': '%(asctime)s %(levelname)s %(name)s: %(message)s'}},
    'handlers': {
        'konsol': {'class': 'logging.StreamHandler', 'formatter': 'oddiy'},
        'fayl': {
            'class': 'logging.handlers.RotatingFileHandler', 'formatter': 'oddiy',
            'filename': BASE_DIR / 'logs' / 'xavfsizlik.log', 'maxBytes': 5 * 1024 * 1024, 'backupCount': 5,
            'encoding': 'utf-8', 'delay': True,
        },
    },
    'loggers': {
        'xavfsizlik': {'handlers': ['fayl', 'konsol'], 'level': 'INFO', 'propagate': False},
        'telegram_bot': {'handlers': ['fayl', 'konsol'], 'level': 'INFO', 'propagate': False},
        'django.security': {'handlers': ['fayl', 'konsol'], 'level': 'WARNING', 'propagate': False},
        'django.request': {'handlers': ['fayl'], 'level': 'ERROR', 'propagate': True},
    },
}

# Testlar: kesh xotirada (urinishlar sanagichi haqiqiy saytga ta'sir qilmaydi), jurnal jim
import sys  # noqa: E402

if len(sys.argv) > 1 and sys.argv[1] == 'test':
    # Dummy: barcha testlar bitta IP dan — cheklov boshqa testlarga ta'sir qilmasin.
    # Cheklovning o'zi core/tests_xavfsizlik.py da LocMem kesh bilan tekshiriladi.
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.dummy.DummyCache'}}
    LOGGING['loggers']['xavfsizlik']['handlers'] = []
    LOGGING['loggers']['telegram_bot']['handlers'] = []
    LOGGING['loggers']['django.security']['handlers'] = []
    LOGGING['loggers']['django.request']['handlers'] = []

# ==========================================================================
# Telegram bot (telegram_bot ilovasi) — hammasi .env da; TOKEN bo'lmasa bot butunlay o'chiq
# ==========================================================================
TELEGRAM_BOT_TOKEN = env('TELEGRAM_BOT_TOKEN').strip()               # @BotFather bergan token (MAXFIY)
TELEGRAM_WEBHOOK_SECRET = env('TELEGRAM_WEBHOOK_SECRET').strip()     # X-Telegram-Bot-Api-Secret-Token (MAXFIY)
TELEGRAM_WEBHOOK_PATH = env('TELEGRAM_WEBHOOK_PATH').strip()         # webhook manzilidagi tasodifiy maxfiy qism
TELEGRAM_BOT_USERNAME = env('TELEGRAM_BOT_USERNAME').strip().lstrip('@')
TELEGRAM_ADMIN_PAROL = env('TELEGRAM_ADMIN_PAROL').strip()           # botdagi /burxon admin paneli (MAXFIY)
# Bildirishnomadagi havolalar uchun sayt manzili (ALLOWED_HOSTS dan olinmaydi), masalan https://texnikum.uz
SAYT_URL = env('SAYT_URL', 'http://127.0.0.1:8000' if DEBUG else '').strip().rstrip('/')
# Xabarlar alohida oqimda (so'rovni kutdirmasdan) yuboriladi; testlarda o'chiriladi
TELEGRAM_FON_REJIM = True

# Testlarda bot HAR DOIM o'chiq (haqiqiy .env tokeni tarmoqqa chiqmasin); testlar kerakli qiymatni override_settings bilan beradi
if len(sys.argv) > 1 and sys.argv[1] == 'test':
    TELEGRAM_BOT_TOKEN = TELEGRAM_WEBHOOK_SECRET = TELEGRAM_WEBHOOK_PATH = TELEGRAM_ADMIN_PAROL = ''
    TELEGRAM_FON_REJIM = False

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
