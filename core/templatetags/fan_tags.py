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
