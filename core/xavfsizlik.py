"""
Sayt xavfsizligi: sarlavhalar (CSP), brute-force himoyasi, xavfsiz redirect.

    XavfsizlikSarlavhalariMiddleware — har bir javobga:
        * Content-Security-Policy (inline skriptlar faqat nonce bilan: {{ request.csp_nonce }})
        * Permissions-Policy, Cross-Origin-Resource-Policy
        * /media/ fayllari uchun «sandbox» — yuklangan fayl ichidagi skript ishlamaydi
          (HTML dars sahifasining skripti ishlaydi, lekin sayt manbasidan ajratilgan holda)
        * tizimga kirgan foydalanuvchi sahifalari keshlanmaydi (Cache-Control: no-store)
    Kirish cheklovi — login + IP va IP bo'yicha xato urinishlar sanaladi, oshsa vaqtincha blok.
    xavfsiz_yol() — faqat sayt ichidagi manzilga qaytarish (open redirect himoyasi).
"""

import hashlib
import logging
import secrets
import time

from django.conf import settings
from django.core.cache import cache
from django.utils.http import url_has_allowed_host_and_scheme

log = logging.getLogger('xavfsizlik')


def _sozlama(kalit, standart):
    return getattr(settings, 'XAVFSIZLIK', {}).get(kalit, standart)


# ==========================================================================
# IP manzil
# ==========================================================================
def mijoz_ip(request):
    """Mijoz IP manzili. X-Forwarded-For faqat ishonchli proksi (nginx) ortida hisobga olinadi."""
    if _sozlama('PROXY_ISHONCHLI', False):
        xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if xff:
            # Oxirgi qiymat — bizning proksi qo'shgani; birinchilarini mijoz soxtalashtira oladi
            return xff.split(',')[-1].strip()[:64]
    return request.META.get('REMOTE_ADDR', '')[:64] or 'nomalum'


def _kalit(*qismlar):
    return 'xvf:' + hashlib.sha256('|'.join(str(q) for q in qismlar).encode('utf-8')).hexdigest()


# ==========================================================================
# Xavfsiz redirect
# ==========================================================================
def xavfsiz_yol(request, url, standart):
    """`url` shu saytga tegishli bo'lsa — uni, aks holda `standart` ni qaytaradi."""
    # Faqat "/..." yo'llar: "abc" kabi qiymat redirect() da URL nomi deb o'qilib, NoReverseMatch (500) beradi
    if url and url.startswith('/') and url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()},
                                               require_https=request.is_secure()):
        return url
    return standart


# ==========================================================================
# Kirishni cheklash (brute-force)
# ==========================================================================
def _sanagich(kalit, muddat):
    yozuv = cache.get(kalit) or {'n': 0, 't': time.time()}
    yozuv['n'] += 1
    cache.set(kalit, yozuv, muddat)
    return yozuv['n']


def login_blok_qoldi(request, login):
    """Blok bo'lsa — qolgan soniyalar, aks holda 0."""
    hozir = time.time()
    for k in (_kalit('blok-login', login.lower(), mijoz_ip(request)), _kalit('blok-ip', mijoz_ip(request))):
        tugash = cache.get(k)
        if tugash and tugash > hozir:
            return int(tugash - hozir) + 1
    return 0


def login_xato(request, login):
    """Muvaffaqiyatsiz urinishni hisobga olish; chegaradan oshsa bloklash."""
    ip, blok = mijoz_ip(request), _sozlama('LOGIN_BLOK_SONIYA', 900)
    n_login = _sanagich(_kalit('xato-login', login.lower(), ip), blok)
    n_ip = _sanagich(_kalit('xato-ip', ip), blok)
    log.warning("Muvaffaqiyatsiz kirish: login=%r ip=%s (%s/%s)", login[:150], ip, n_login, n_ip)
    if n_login >= _sozlama('LOGIN_URINISH', 5):
        cache.set(_kalit('blok-login', login.lower(), ip), time.time() + blok, blok)
        log.warning("Login bloklandi: login=%r ip=%s, %s soniya", login[:150], ip, blok)
    if n_ip >= _sozlama('LOGIN_IP_URINISH', 20):
        cache.set(_kalit('blok-ip', ip), time.time() + blok, blok)
        log.warning("IP bloklandi: ip=%s, %s soniya", ip, blok)


def login_muvaffaqiyat(request, login):
    cache.delete(_kalit('xato-login', login.lower(), mijoz_ip(request)))
    log.info("Kirish: login=%r ip=%s", login[:150], mijoz_ip(request))


def royxat_cheklovi_oshdimi(request):
    """Bitta IP dan soatiga ruxsat etilgandan ko'p hisob ochilmasin."""
    n = (cache.get(_kalit('royxat', mijoz_ip(request))) or {'n': 0})['n']
    return n >= _sozlama('ROYXAT_IP_SOAT', 5)


def royxat_hisobla(request):
    _sanagich(_kalit('royxat', mijoz_ip(request)), 60 * 60)


# ==========================================================================
# Xavfsizlik sarlavhalari
# ==========================================================================
def _csp(nonce):
    qoidalar = [
        "default-src 'self'",
        f"script-src 'self' 'nonce-{nonce}'",
        "style-src 'self' 'unsafe-inline'",          # style="--delay:..." atributlari uchun
        "img-src 'self' data: https:",
        "font-src 'self' data:",
        "media-src 'self' https:",
        "frame-src 'self' https:",                   # YouTube, Google, Vimeo va o'qituvchi qo'shgan sahifalar:
                                                     # begonasi sandbox'da (formasiz), skriptlar baribir faqat nonce bilan
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
        "manifest-src 'self'",
        "worker-src 'self'",
    ]
    if not settings.DEBUG:
        qoidalar.append('upgrade-insecure-requests')
    return '; '.join(qoidalar)


MEDIA_CSP = ("default-src 'none'; img-src 'self' data:; media-src 'self'; style-src 'unsafe-inline'; "
             "frame-ancestors 'self'; sandbox")
# Yuklangan HTML (interaktiv dars sahifasi): skriptlari ishlaydi, lekin sandbox'da — «allow-same-origin» yo'q,
# ya'ni sahifa begona (opaque) manbada ochiladi: sayt cookie/sessiyasi, CSRF tokeni va boshqa sahifalarga kira olmaydi.
# Formalar va yuqori oynani boshqarish ham taqiqlangan. To'g'ridan-to'g'ri ochilsa ham shu qoida ishlaydi.
# HTML ni faqat o'qituvchi/admin yuklaydi; shunda ham forma yuborish va yuklab olishga majburlash taqiqlangan.
HTML_CSP = ("default-src 'self' https: data: blob: 'unsafe-inline' 'unsafe-eval'; form-action 'none'; "
            "frame-ancestors 'self'; sandbox allow-scripts allow-popups allow-modals")
PERMISSIONS = ('accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), '
               'payment=(), usb=(), browsing-topics=(), '
               f'fullscreen=(self "https://www.youtube-nocookie.com" "https://www.youtube.com")')


class XavfsizlikSarlavhalariMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.media = '/' + settings.MEDIA_URL.lstrip('/')
        self.yopiq = self.media + 'topshiriqlar/'

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(18)
        if request.path.startswith(self.yopiq):
            # Talabalar javob fayllari faqat ruxsat tekshiradigan view orqali (talaba:javob_fayli)
            from django.http import HttpResponseNotFound
            return HttpResponseNotFound()
        javob = self.get_response(request)
        h = javob.headers

        if request.path.startswith(self.media):
            # Yuklangan fayllar: PDF brauzerda ochilsin, qolganlari (SVG/HTML va h.k.) — sandbox
            if 'application/pdf' in h.get('Content-Type', ''):
                h['Content-Security-Policy'] = "frame-ancestors 'self'"
            elif request.path.lower().endswith(('.html', '.htm')):
                h['Content-Security-Policy'] = HTML_CSP
            else:
                h['Content-Security-Policy'] = MEDIA_CSP
            h['X-Frame-Options'] = 'SAMEORIGIN'          # PDF material sahifa ichidagi iframe'da ochiladi
            h.setdefault('Cross-Origin-Resource-Policy', 'same-origin')
            return javob

        h.setdefault('Content-Security-Policy', _csp(request.csp_nonce))
        h.setdefault('Permissions-Policy', PERMISSIONS)
        h.setdefault('Cross-Origin-Resource-Policy', 'same-origin')
        h.setdefault('X-Permitted-Cross-Domain-Policies', 'none')
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated and 'Cache-Control' not in h:
            h['Cache-Control'] = 'private, no-store'
        return javob
