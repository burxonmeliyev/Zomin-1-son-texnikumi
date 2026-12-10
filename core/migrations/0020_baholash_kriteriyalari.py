"""Fan ishchi dasturlaridagi baholash kriteriyalari (2–5 baho) indikatorlarga yoziladi."""
import json
from pathlib import Path

from django.db import migrations

MANBA = Path(__file__).resolve().parent.parent / 'fan_kriteriyalar.json'


def yozish(apps, schema_editor):
    KasbFani = apps.get_model('core', 'KasbFani')
    for nom, kriteriyalar in json.loads(MANBA.read_text(encoding='utf-8')).items():
        f = KasbFani.objects.filter(nom=nom).first()
        if f is None or not isinstance(f.panel, dict):
            continue
        raqamlar = {n.get('id'): n.get('raqam') or i for i, n in enumerate(f.panel.get('natijalar') or [], 1)}
        sanoq = {}
        for ind in f.panel.get('indikatorlar') or []:
            raqam = raqamlar.get(ind.get('natija'))
            if raqam is None:
                continue
            sanoq[raqam] = sanoq.get(raqam, 0) + 1
            k = kriteriyalar.get(f'{raqam}.{sanoq[raqam]}')
            if k and not ind.get('kriteriyalar'):     # admin kiritgani o'zgartirilmaydi
                ind['kriteriyalar'] = k
        f.save(update_fields=['panel'])


class Migration(migrations.Migration):
    dependencies = [('core', '0019_operatsion_tizimlar')]
    operations = [migrations.RunPython(yozish, migrations.RunPython.noop)]
