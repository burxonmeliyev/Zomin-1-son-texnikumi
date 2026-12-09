from django import template
from django.urls import reverse

from core.fan_xizmat import fan_slugi, modul_fani

register = template.Library()


@register.simple_tag
def natija_url(raqami):
    """To'liq modulli fanning natija sahifasi (eski /dastur/natija/<n>/ o'rniga)."""
    fan = modul_fani()
    if fan is None:
        return reverse('courses:dastur')
    return reverse('core:fan_natija', args=[fan_slugi(fan), raqami])


@register.simple_tag
def modul_fan():
    """To'liq modulli fan: {'nom', 'url'} yoki None (mavzu sahifasi yo'lida «Fanlar / <Fan>» uchun)."""
    fan = modul_fani()
    return {'nom': fan.nom, 'url': reverse('core:fan', args=[fan_slugi(fan)])} if fan else None
