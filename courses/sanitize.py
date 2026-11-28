"""
Mavzu bayoni uchun server tomonidagi HTML tozalagich (tashqi kutubxonasiz).
Faqat ruxsat etilgan teglar va atributlar qoladi; skriptlar, uslublar,
hodisa atributlari (onclick ...) va javascript: havolalari olib tashlanadi.
"""

from html import escape
from html.parser import HTMLParser

RUXSAT_TEGLAR = {
    'p', 'br', 'b', 'strong', 'i', 'em', 'u', 's', 'sub', 'sup',
    'h2', 'h3', 'h4', 'ul', 'ol', 'li', 'a', 'blockquote', 'code', 'pre',
    'table', 'thead', 'tbody', 'tr', 'th', 'td', 'hr', 'img',
}
BOSH_TEGLAR = {'br', 'hr', 'img'}
ICHIDAGISI_OCHIRILADI = {'script', 'style', 'iframe', 'object', 'embed', 'template', 'noscript'}
RUXSAT_ATRIBUTLAR = {
    'a': {'href', 'title'},
    'img': {'src', 'alt', 'width', 'height'},
    'td': {'colspan', 'rowspan'},
    'th': {'colspan', 'rowspan'},
}
XAVFSIZ_SXEMALAR = ('http://', 'https://', 'mailto:', 'tel:', '/', '#')


def _xavfsiz_url(url):
    u = (url or '').strip()
    return u.lower().startswith(XAVFSIZ_SXEMALAR) or ('://' not in u and ':' not in u.split('/')[0])


class _Tozalagich(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.chiqish = []
        self.ochiq = []
        self.yashirin = 0

    def handle_starttag(self, tag, attrs):
        if tag in ICHIDAGISI_OCHIRILADI:
            self.yashirin += 1
            return
        if tag == 'h1':                 # h1 sahifa sarlavhasi uchun band
            tag = 'h2'
        if self.yashirin or tag not in RUXSAT_TEGLAR:
            return
        qismlar = []
        for nom, qiymat in attrs:
            if nom not in RUXSAT_ATRIBUTLAR.get(tag, set()) or qiymat is None:
                continue
            if nom in ('href', 'src') and not _xavfsiz_url(qiymat):
                continue
            qismlar.append(f' {nom}="{escape(qiymat, quote=True)}"')
        if tag == 'a':
            qismlar.append(' rel="noopener"')
        self.chiqish.append(f"<{tag}{''.join(qismlar)}>")
        if tag not in BOSH_TEGLAR:
            self.ochiq.append(tag)

    def handle_endtag(self, tag):
        if tag in ICHIDAGISI_OCHIRILADI:
            self.yashirin = max(self.yashirin - 1, 0)
            return
        if tag == 'h1':
            tag = 'h2'
        if self.yashirin or tag not in self.ochiq:
            return
        while self.ochiq:
            t = self.ochiq.pop()
            self.chiqish.append(f"</{t}>")
            if t == tag:
                break

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_data(self, data):
        if not self.yashirin:
            self.chiqish.append(escape(data, quote=False))

    def natija(self):
        while self.ochiq:
            self.chiqish.append(f"</{self.ochiq.pop()}>")
        return ''.join(self.chiqish)


def html_tozalash(html):
    if not html:
        return ''
    t = _Tozalagich()
    t.feed(html)
    t.close()
    return t.natija()
