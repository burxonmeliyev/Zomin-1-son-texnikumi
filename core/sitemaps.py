"""Qidiruv tizimlari uchun sayt xaritasi: /sitemap.xml"""

from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from courses.models import Mavzu, OqitishNatijasi

from .models import BlogPost


class StatikSahifalar(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return ['core:home', 'courses:dastur', 'courses:glossariy', 'courses:media', 'core:blog']

    def location(self, item):
        return reverse(item)


class NatijalarSitemap(Sitemap):
    changefreq = 'monthly'
    priority = 0.6

    def items(self):
        return OqitishNatijasi.objects.order_by('raqami')

    def location(self, obj):
        return reverse('courses:natija', args=[obj.raqami])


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
    'natijalar': NatijalarSitemap,
    'mavzular': MavzularSitemap,
    'blog': BlogSitemap,
}
