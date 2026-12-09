"""Qidiruv tizimlari uchun sayt xaritasi: /sitemap.xml"""

from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from courses.models import Mavzu

from .models import BlogPost


class StatikSahifalar(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return ['core:home', 'courses:dastur', 'courses:glossariy', 'courses:media', 'core:blog']

    def location(self, item):
        return reverse(item)


class FanlarSitemap(Sitemap):
    """Barcha faol fanlar va ularning natija sahifalari (fan sahifasi: /fan/<slug>/...)."""
    changefreq = 'monthly'
    priority = 0.6

    def items(self):
        from .fan_xizmat import barcha_fanlar
        manzillar = []
        for f in barcha_fanlar():
            manzillar.append(f.url)
            manzillar += [f.natija_url(n.raqami) for n in f.natijalar]
        return manzillar

    def location(self, item):
        return item


class MavzularSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.7

    def items(self):
        return Mavzu.objects.order_by('tartib')

    def lastmod(self, obj):
        return obj.yangilangan


class BlogSitemap(Sitemap):
    changefreq = 'monthly'
    priority = 0.5

    def items(self):
        return BlogPost.objects.chop_etilgan()

    def lastmod(self, obj):
        return obj.yangilangan


SITEMAPS = {
    'sahifalar': StatikSahifalar,
    'fanlar': FanlarSitemap,
    'mavzular': MavzularSitemap,
    'blog': BlogSitemap,
}
