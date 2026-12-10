"""
Telegramga doimiy (keep-alive) HTTPS ulanish — faqat stdlib.

urllib har bir so'rovda yangi TLS ulanish ochadi (har biriga ~0.4 soniya). Bu yerda har bir oqim
bitta ulanishni ochiq saqlab, qayta ishlatadi. `ochish()` urllib.request.urlopen kabi ishlaydi:
javobni `with` ichida o'qiladi, xatolar urllib.error.HTTPError / URLError ko'rinishida chiqadi.
"""

import http.client
import io
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

BOSH_TURISH = 50            # soniya: shundan uzoq ishlatilmagan ulanish yangidan ochiladi

_oqim = threading.local()


def _yop():
    ulanish = getattr(_oqim, 'ulanish', None)
    if ulanish is not None:
        ulanish.close()
    _oqim.ulanish = None


def ochish(so_rov, timeout):
    url = urllib.parse.urlsplit(so_rov.full_url)
    if urllib.request.getproxies().get('https'):        # proksi sozlangan bo'lsa — odatdagi yo'l
        return urllib.request.urlopen(so_rov, timeout=timeout)

    if getattr(_oqim, 'ulanish', None) is not None and time.monotonic() - _oqim.vaqt > BOSH_TURISH:
        _yop()
    while True:
        eski = getattr(_oqim, 'ulanish', None) is not None
        if not eski:
            _oqim.ulanish = http.client.HTTPSConnection(url.netloc, timeout=timeout)
        try:
            _oqim.ulanish.request('POST', url.path, body=so_rov.data, headers=dict(so_rov.header_items()))
            javob = _oqim.ulanish.getresponse()
            tana = javob.read()
            break
        except (ConnectionError, http.client.CannotSendRequest) as e:
            _yop()
            if not eski:                                 # yangi ulanishda ham xato — qaytarib bo'lmaydi
                raise urllib.error.URLError(e) from None
        except (OSError, http.client.HTTPException) as e:
            _yop()                                       # timeout: xabar ketgan bo'lishi mumkin, takrorlamaymiz
            raise urllib.error.URLError(e) from None

    _oqim.vaqt = time.monotonic()
    if javob.will_close:
        _yop()
    if javob.status >= 400:
        raise urllib.error.HTTPError(so_rov.full_url, javob.status, javob.reason, javob.headers, io.BytesIO(tana))
    return io.BytesIO(tana)
