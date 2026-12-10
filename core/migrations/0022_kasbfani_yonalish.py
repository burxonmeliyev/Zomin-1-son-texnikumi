from django.db import migrations, models
import django.db.models.deletion


def biriktirish(apps, schema_editor):
    """Mavjud fanlar 30610403 yo'nalishiga biriktiriladi."""
    KasbFani = apps.get_model('core', 'KasbFani')
    y = apps.get_model('akademik', 'Yonalish').objects.filter(kodi='30610403').first()
    if y:
        KasbFani.objects.filter(yonalish__isnull=True).update(yonalish=y)


class Migration(migrations.Migration):
    dependencies = [('core', '0020_baholash_kriteriyalari'), ('akademik', '0002_boshlangich_yonalish')]
    operations = [
        migrations.AddField(
            model_name='kasbfani',
            name='yonalish',
            field=models.ForeignKey(blank=True, help_text="Fan bosh sahifada shu yo'nalish menyusida chiqadi.", null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='kasb_fanlari', to='akademik.yonalish', verbose_name="Yo'nalish"),
        ),
        migrations.RunPython(biriktirish, migrations.RunPython.noop),
    ]
