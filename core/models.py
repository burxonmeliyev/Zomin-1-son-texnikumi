# =============================================================================
#  Raqamli ta'lim resursi — LMS platforma
#  © 2026-2027 Ostonoqulov O'rol Alisher o'g'li (muallif)
#  © 2026-2027 Meliyev Burxon Ilxomovich (dasturchi)
#  Zomin tumani 1-son texnikumi. Barcha huquqlar himoyalangan.
#  Mualliflik ma'lumotlarini o'zgartirish taqiqlanadi. Litsenziya: LICENSE fayli.
#  Watermark: ZMN-1STX-LMS-OOA-MBI-2027
# =============================================================================
import re

from django.conf import settings
from django.core.validators import FileExtensionValidator

from django.db import models
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver
from django.utils.translation import gettext_lazy as _

from courses.models import RUXSAT_ETILGAN_KENGAYTMALAR


def _tel_havola(telefon):
    """tel: havolasi uchun faqat + va raqamlar."""
    return re.sub(r'[^\d+]', '', telefon or '')


def _tg_havola(telegram):
    """'@username' / 't.me/username' / to'liq havola -> https://t.me/username"""
    t = (telegram or '').strip()
    if not t:
        return ''
    if t.startswith(('http://', 'https://')):
        return t
    return 'https://t.me/' + t.replace('t.me/', '').lstrip('@')


def _tg_nomi(telegram):
    t = (telegram or '').strip().rstrip('/')
    if not t:
        return ''
    return '@' + t.split('/')[-1].lstrip('@')


class SaytMalumoti(models.Model):
    """
    Sayt haqidagi umumiy ma'lumot — SINGLETON (bazada faqat bitta yozuv, pk=1).
    Barcha sahifalarga context processor orqali `sayt` nomi bilan uzatiladi.
    """

    class TalimDarajasi(models.TextChoices):
        BOSHLANGICH = 'boshlangich', _("Boshlang'ich ta'lim")
        ORTA = 'orta', _("O'rta ta'lim")
        ORTA_MAXSUS = 'orta_maxsus', _("Oliy ta'lim, fan va innovatsiyalar vazirligi")

    class FanTuri(models.TextChoices):
        UMUMTALIM = 'umumtalim', _("Umumta'lim fani")
        UMUMKASBIY = 'umumkasbiy', _("Umumkasbiy fan")
        MAXSUS = 'maxsus', _("Maxsus fan")
        OQUV_AMALIYOTI = 'oquv_amaliyoti', _("O'quv amaliyoti")

    # --- Ta'lim muassasasi ---------------------------------------------------
    muassasa_nomi = models.CharField("Muassasaning to'liq nomi", max_length=255)
    muassasa_qisqa_nomi = models.CharField("Muassasaning qisqa nomi", max_length=100)
    logotip = models.ImageField(
        "Logotip", upload_to='sayt/logotip/', blank=True,
        help_text="Kvadrat shakldagi PNG/SVG/JPG rasm tavsiya etiladi.",
    )
    viloyat = models.CharField("Viloyat", max_length=100, blank=True)
    tuman = models.CharField("Tuman", max_length=100, blank=True)
    manzil = models.CharField("Manzil", max_length=255, blank=True)
    telefon = models.CharField(
        "Telefon", max_length=50, blank=True, help_text="Masalan: +998 90 123 45 67",
    )
    telefon_2 = models.CharField(
        "Qo'shimcha telefon", max_length=50, blank=True, help_text="Ixtiyoriy",
    )
    email = models.EmailField("Elektron pochta", blank=True)
    email_2 = models.EmailField("Qo'shimcha elektron pochta", blank=True, help_text="Ixtiyoriy")
    veb_sayt = models.URLField("Veb-sayt", blank=True)
    telegram = models.CharField(
        "Telegram", max_length=150, blank=True,
        help_text="@username yoki to'liq havola (https://t.me/...)",
    )
    telegram_2 = models.CharField(
        "Qo'shimcha Telegram", max_length=150, blank=True,
        help_text="Ixtiyoriy. @username yoki to'liq havola",
    )
    ish_vaqti = models.CharField(
        "Ish vaqti", max_length=150, blank=True,
        help_text="Ixtiyoriy. Masalan: Dushanba–Shanba, 08:00–17:00",
    )
    xarita_havolasi = models.URLField(
        "Xarita havolasi", max_length=500, blank=True,
        help_text="Ixtiyoriy. Google yoki Yandex xaritadagi havola — kiritilsa, manzil bosiladigan bo'ladi.",
    )

    # --- Muallif -------------------------------------------------------------
    muallif_fish = models.CharField("F.I.Sh", max_length=200)
    muallif_lavozimi = models.CharField("Lavozimi", max_length=255, blank=True)
    muallif_rasmi = models.ImageField(
        "Rasmi", upload_to='sayt/muallif/', blank=True,
        help_text="Kvadrat shakldagi portret rasm tavsiya etiladi.",
    )
    muallif_tajribasi = models.PositiveSmallIntegerField(
        "Ish tajribasi (yil)", null=True, blank=True,
    )
    muallif_haqida = models.TextField("Qisqacha ma'lumot", blank=True)

    # --- Raqamli resurs ------------------------------------------------------
    fan_nomi = models.CharField("Fan / modul nomi", max_length=255)
    talim_darajasi = models.CharField(
        "Ta'lim darajasi", max_length=20,
        choices=TalimDarajasi.choices, default=TalimDarajasi.ORTA_MAXSUS,
    )
    fan_turi = models.CharField(
        "Fan turi", max_length=20,
        choices=FanTuri.choices, default=FanTuri.UMUMTALIM,
    )
    nominatsiya = models.CharField("Nominatsiya", max_length=255, blank=True)
    soat_hajmi = models.PositiveSmallIntegerField(
        "Modul hajmi (akademik soat)", null=True, blank=True,
    )
    kredit = models.DecimalField(
        "Kredit", max_digits=4, decimal_places=1, null=True, blank=True,
    )
    oquv_yili = models.CharField(
        "O'quv yili", max_length=20, blank=True, help_text="Masalan: 2026–2027",
    )
    tavsif = models.TextField("Qisqacha tavsif", blank=True)
    hero_rasm = models.ImageField(
        "Bosh sahifa rasmi (ixtiyoriy)", upload_to='sayt/hero/', blank=True,
        help_text="Yuklanmasa, bosh sahifada SVG illyustratsiya ko'rsatiladi.",
    )

    # --- Mutaxassislik va modul ---------------------------------------------
    talim_yonalishi = models.CharField(
        "Ta'lim yo'nalishi (nomi va kodi)", max_length=255, blank=True,
    )
    mutaxassislik_kodi = models.CharField("Mutaxassislik kodi", max_length=30, blank=True)
    mutaxassislik_nomi = models.CharField("Kasb / mutaxassislik nomi", max_length=255, blank=True)
    kvalifikatsiya = models.CharField("Kvalifikatsiya", max_length=255, blank=True)
    modul_kodi = models.CharField("Modul kodi", max_length=30, blank=True)
    prerekvizit = models.CharField(
        "Prerekvizit", max_length=255, blank=True, help_text="Agar mavjud bo'lsa",
    )
    korekvizit = models.CharField(
        "Korekvizit", max_length=255, blank=True, help_text="Agar mavjud bo'lsa",
    )

    # --- Ko'rik-tanlov -------------------------------------------------------
    tanlov_nomi = models.CharField("Tanlov nomi", max_length=255, blank=True)
    tanlov_yili = models.PositiveSmallIntegerField("Tanlov yili", null=True, blank=True)

    # --- Tizim sozlamalari ---------------------------------------------------
    oqituvchi_avto_tasdiq = models.BooleanField(
        "O'qituvchilarni avtomatik tasdiqlash", default=True,
        help_text="Yoqilgan bo'lsa, ro'yxatdan o'tgan o'qituvchi darhol o'qituvchi paneliga kiradi. "
                  "O'chirilgan bo'lsa, super admin tasdiqlaydi.",
    )
    royxatdan_otish_ochiq = models.BooleanField(
        "Ro'yxatdan o'tish ochiq", default=True,
        help_text="O'chirilsa, saytda yangi hisob ochib bo'lmaydi (faqat super admin qo'sha oladi).",
    )

    # --- Test sozlamalari -----------------------------------------------------
    class JavobKorsatish(models.TextChoices):
        DARHOL = 'darhol', "Har urinishdan keyin darhol"
        TUGAGACH = 'tugagach', "Urinishlar tugagach yoki 100% olinganda"
        YOQ = 'yoq', "Hech qachon (faqat to'g'ri / noto'g'ri belgisi)"

    test_urinish_limiti = models.PositiveSmallIntegerField(
        "Test urinishlari soni", default=3,
        help_text="Talaba bitta mavzu testini necha marta topshira oladi. 0 — cheklanmagan.",
    )
    test_vaqti = models.PositiveSmallIntegerField(
        "Test vaqti (daqiqa)", default=0,
        help_text="Vaqt tugaganda test avtomatik topshiriladi. 0 — vaqt cheklanmagan.",
    )
    test_aralashtirish = models.BooleanField(
        "Savol va variantlarni aralashtirish", default=True,
        help_text="Har urinishda savollar va javob variantlari tartibi boshqacha bo'ladi.",
    )
    test_javoblarni_korsatish = models.CharField(
        "To'g'ri javoblarni ko'rsatish", max_length=10,
        choices=JavobKorsatish.choices, default=JavobKorsatish.TUGAGACH,
    )

    class Meta:
        verbose_name = "Sayt ma'lumoti"
        verbose_name_plural = "Sayt ma'lumotlari"

    def __str__(self):
        return f"{self.fan_nomi} — {self.muassasa_qisqa_nomi}"

    # --- Singleton mantiqi ---------------------------------------------------
    def save(self, *args, **kwargs):
        self.pk = 1  # har doim bitta yozuv
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        # Yagona yozuv o'chirilmaydi
        return 0, {}

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(
            pk=1,
            defaults={
                'muassasa_nomi': "Ta'lim muassasasi",
                'muassasa_qisqa_nomi': "Muassasa",
                'muallif_fish': "Muallif",
                'fan_nomi': "Fan nomi",
            },
        )
        return obj

    # --- Shablon uchun yordamchi xususiyatlar -------------------------------
    @property
    def muallif_bosh_harflari(self):
        """'Xudoyberdiyev Berdiyor ...' -> 'XB' (rasm bo'lmaganda doira uchun)."""
        qismlar = [q for q in self.muallif_fish.split() if q[:1].isalpha()]
        return ''.join(q[0] for q in qismlar[:2]).upper() or '?'

    @property
    def telefon_havola(self):
        return _tel_havola(self.telefon)

    @property
    def telegram_havola(self):
        return _tg_havola(self.telegram)

    @property
    def telegram_nomi(self):
        return _tg_nomi(self.telegram)

    @property
    def aloqa_kartochkalari(self):
        """
        Bosh sahifadagi aloqa kartochkalari. Asosiy maydonlar bo'sh bo'lsa ham
        chiqadi ("Kiritilmagan"), qo'shimchalari esa faqat to'ldirilganda.
        Har biri: (yorliq, ikonka, qiymat, havola, yangi_oynada, majburiy)
        """
        manzil_havola = self.xarita_havolasi if self.manzil else ''
        kartochkalar = [
            (_("Manzil"), 'bi-pin-map', self.manzil, manzil_havola, True, True),
            (_("Telefon"), 'bi-telephone', self.telefon,
             'tel:' + _tel_havola(self.telefon) if self.telefon else '', False, True),
            (_("Qo'shimcha telefon"), 'bi-telephone-plus', self.telefon_2,
             'tel:' + _tel_havola(self.telefon_2) if self.telefon_2 else '', False, False),
            (_("Elektron pochta"), 'bi-envelope', self.email,
             'mailto:' + self.email if self.email else '', False, True),
            (_("Qo'shimcha elektron pochta"), 'bi-envelope-plus', self.email_2,
             'mailto:' + self.email_2 if self.email_2 else '', False, False),
            (_("Telegram"), 'bi-telegram', _tg_nomi(self.telegram), _tg_havola(self.telegram), True, True),
            (_("Qo'shimcha Telegram"), 'bi-telegram', _tg_nomi(self.telegram_2),
             _tg_havola(self.telegram_2), True, False),
            (_("Ish vaqti"), 'bi-clock', self.ish_vaqti, '', False, False),
        ]
        return [
            {'yorliq': y, 'ikonka': i, 'qiymat': q, 'havola': h, 'yangi_oyna': o}
            for y, i, q, h, o, majburiy in kartochkalar if q or majburiy
        ]

    @property
    def footer_aloqalari(self):
        """Footer uchun: faqat to'ldirilgan aloqalar (bo'shlari ko'rsatilmaydi)."""
        return [k for k in self.aloqa_kartochkalari if k['qiymat'] and k['ikonka'] != 'bi-clock']

    @property
    def mutaxassislik(self):
        """'30610403 — Kompyuter tarmoqlari va IT-servis'"""
        return ' — '.join(q for q in (self.mutaxassislik_kodi, self.mutaxassislik_nomi) if q)

    @property
    def modul(self):
        """'KT.01 — Kompyuter tizimlari' (kod bo'lmasa — faqat nom)"""
        return ' — '.join(q for q in (self.modul_kodi, self.fan_nomi) if q)

    @property
    def kredit_matn(self):
        if self.kredit is None:
            return ''
        return f"{self.kredit.normalize():f}"

    @property
    def joylashuv(self):
        """'Jizzax viloyati, Zomin tumani'"""
        return ', '.join(q for q in (self.viloyat, self.tuman) if q)


# ==========================================================================
# Blog: yangiliklar va maqolalar (super admin va "blog" ruxsatli admin qo'shadi)
# ==========================================================================
class BlogPostQuerySet(models.QuerySet):
    def chop_etilgan(self):
        """Saytda ko'rinadigan postlar: holati «chop etilgan» va sanasi kelgan."""
        from django.utils import timezone
        return self.filter(holati=BlogPost.Holat.CHOP, chop_sanasi__lte=timezone.now())


class BlogPost(models.Model):
    class Holat(models.TextChoices):
        QORALAMA = 'qoralama', _("Qoralama")
        CHOP = 'chop', _("Chop etilgan")

    sarlavha = models.CharField("Sarlavha", max_length=200)
    slug = models.SlugField("Havola nomi", max_length=220, unique=True, blank=True,
                            help_text="Bo'sh qoldirilsa, sarlavhadan avtomatik yaratiladi.")
    qisqacha = models.TextField(
        "Qisqacha mazmuni", max_length=400, blank=True,
        help_text="Bosh sahifa va ro'yxatdagi kartochkada ko'rinadi (400 belgigacha).",
    )
    rasm = models.ImageField("Muqova rasmi", upload_to='blog/', blank=True,
                             help_text="Ixtiyoriy. Gorizontal (16:9) rasm tavsiya etiladi.")
    matn = models.TextField("Matn")
    holati = models.CharField("Holati", max_length=10, choices=Holat.choices, default=Holat.CHOP)
    chop_sanasi = models.DateTimeField(
        "Chop etish sanasi", default=None, null=True, blank=True,
        help_text="Bo'sh qoldirilsa — hozirgi vaqt. Kelajakdagi sana qo'yilsa, o'sha vaqtda ko'rinadi.",
    )
    muallif = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Muallif", on_delete=models.SET_NULL,
        null=True, blank=True, related_name='blog_postlari',
    )
    yaratilgan = models.DateTimeField("Yaratilgan", auto_now_add=True)
    yangilangan = models.DateTimeField("Yangilangan", auto_now=True)

    objects = BlogPostQuerySet.as_manager()

    class Meta:
        verbose_name = "Blog post"
        verbose_name_plural = "Blog postlari"
        ordering = ['-chop_sanasi', '-id']

    def __str__(self):
        return self.sarlavha

    def save(self, *args, **kwargs):
        from django.utils import timezone
        from django.utils.text import slugify

        from courses.sanitize import html_tozalash

        self.matn = html_tozalash(self.matn)          # XSS himoyasi
        if self.chop_sanasi is None:
            self.chop_sanasi = timezone.now()
        if not self.slug:
            asos = (slugify(self.sarlavha) or 'post')[:200]
            slug, n = asos, 2
            while BlogPost.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{asos}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('core:blog_post', args=[self.slug])

    @property
    def korinadimi(self):
        from django.utils import timezone
        return self.holati == self.Holat.CHOP and self.chop_sanasi and self.chop_sanasi <= timezone.now()

    @property
    def annotatsiya(self):
        """Kartochka uchun qisqa matn: `qisqacha` yoki matn boshidan."""
        from django.utils.html import strip_tags
        from django.utils.text import Truncator
        return self.qisqacha or Truncator(strip_tags(self.matn)).words(30)

    @property
    def oqish_vaqti(self):
        """Taxminiy o'qish vaqti (daqiqa)."""
        from django.utils.html import strip_tags
        return max(1, round(len(strip_tags(self.matn).split()) / 200))

    @property
    def muallif_nomi(self):
        u = self.muallif
        if u is None:
            return ''
        return u.get_full_name() or u.username


@receiver(post_delete, sender=BlogPost)
def _blog_rasmini_ochirish(sender, instance, **kwargs):
    if instance.rasm:
        instance.rasm.delete(save=False)


@receiver(pre_save, sender=BlogPost)
def _eski_rasmni_ochirish(sender, instance, **kwargs):
    """Rasm almashtirilsa yoki tozalansa — eski fayl diskdan o'chiriladi."""
    if not instance.pk:
        return
    eski = BlogPost.objects.filter(pk=instance.pk).values_list('rasm', flat=True).first()
    if eski and eski != (instance.rasm.name if instance.rasm else ''):
        instance.rasm.storage.delete(eski)


# ==========================================================================
# Bosh sahifadagi o'qituvchilar slayd-shousi (super admin va «oqituvchilar» ruxsatli admin qo'shadi)
# ==========================================================================
class OqituvchiQuerySet(models.QuerySet):
    def korinadigan(self):
        return self.filter(faol=True)


class Oqituvchi(models.Model):
    fish = models.CharField("F.I.Sh.", max_length=200)
    lavozim = models.CharField("Lavozimi", max_length=200,
                               help_text="Masalan: Kompyuter tizimlari fani o'qituvchisi")
    rasm = models.ImageField(
        "Rasmi", upload_to='oqituvchilar/', blank=True,
        help_text="Kvadrat (1:1) yoki portret rasm tavsiya etiladi. Bo'lmasa — bosh harflar ko'rsatiladi.",
    )
    fan = models.CharField("Fan / yo'nalish", max_length=200, blank=True)
    tajriba = models.PositiveSmallIntegerField("Pedagogik tajriba (yil)", null=True, blank=True)
    tartib = models.PositiveSmallIntegerField("Tartib raqami", default=1,
                                              help_text="Slayd-shouda kichik raqam oldinroq chiqadi.")
    faol = models.BooleanField("Bosh sahifada ko'rinsin", default=True)
    yaratilgan = models.DateTimeField("Qo'shilgan", auto_now_add=True)

    objects = OqituvchiQuerySet.as_manager()

    class Meta:
        verbose_name = "O'qituvchi (bosh sahifa)"
        verbose_name_plural = "O'qituvchilar (bosh sahifa)"
        ordering = ['tartib', 'fish', 'id']

    def __str__(self):
        return self.fish

    @property
    def bosh_harflar(self):
        return ''.join(q[0] for q in self.fish.split()[:2] if q).upper() or '?'

    def save(self, *args, **kwargs):
        # Rasm almashtirilsa — eski faylni diskdan o'chirish
        if self.pk:
            eski = Oqituvchi.objects.filter(pk=self.pk).values_list('rasm', flat=True).first()
            if eski and eski != (self.rasm.name if self.rasm else ''):
                self.rasm.storage.delete(eski)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        rasm = self.rasm.name if self.rasm else ''
        natija = super().delete(*args, **kwargs)
        if rasm:
            self.rasm.storage.delete(rasm)
        return natija


# ==========================================================================
# Bosh sahifadagi «Kompyuter tarmoqlari va IT-servis» fanlari (admin panelda boshqariladi)
# ==========================================================================
class KasbFani(models.Model):
    yonalish = models.ForeignKey(
        'akademik.Yonalish', verbose_name="Yo'nalish", on_delete=models.SET_NULL,
        null=True, blank=True, related_name='kasb_fanlari',
        help_text="Fan bosh sahifada shu yo'nalish menyusida chiqadi.",
    )
    nom = models.CharField("Fan nomi", max_length=200)
    soat = models.PositiveSmallIntegerField("Soat", default=0)
    tartib = models.PositiveSmallIntegerField("Tartib raqami", default=1,
                                              help_text="Kichik raqam oldinroq chiqadi.")
    faol = models.BooleanField("Bosh sahifada ko'rinsin", default=True)
    modul_ulangan = models.BooleanField(
        "To'liq o'quv dasturi (modul) ochilsin", default=False,
        help_text="Faqat «Kompyuter tizimlari» uchun: bosilganda mavzular, natijalar, pasport va boshqa "
                  "modul ma'lumotlari ochiladi (ular «O'quv dasturi» bo'limlarida tahrirlanadi).",
    )
    tavsif = models.TextField("Fan haqida", blank=True,
                              help_text="Karta bosilganda ochiladigan oynadagi asosiy matn.")
    natijalar = models.TextField("O'qitish natijalari", blank=True, help_text="Har birini yangi qatordan yozing.")
    mavzular = models.TextField("Mavzular", blank=True, help_text="Har birini yangi qatordan yozing.")
    havolalar = models.TextField(
        "Materiallar / havolalar", blank=True,
        help_text="Har bir qatorga: Nomi | https://havola  (yoki faqat havola).",
    )
    panel = models.JSONField("Fan paneli ma'lumotlari", default=dict, blank=True)
    yaratilgan = models.DateTimeField("Qo'shilgan", auto_now_add=True)

    class Meta:
        verbose_name = "Kasb fani (bosh sahifa)"
        verbose_name_plural = "Kasb fanlari (bosh sahifa)"
        ordering = ['tartib', 'id']

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        from courses.sanitize import html_tozalash
        self.tavsif = html_tozalash(self.tavsif)          # XSS himoyasi
        maydonlar = kwargs.get('update_fields')
        moslash = maydonlar is None or {'nom', 'soat', 'yonalish'} & set(maydonlar)
        eski = (KasbFani.objects.filter(pk=self.pk).values_list('yonalish_id', 'nom').first()
                if self.pk and moslash else None)
        super().save(*args, **kwargs)
        if moslash and self.yonalish_id:
            self._yonalish_fanini_moslash(eski)

    def _yonalish_fanini_moslash(self, eski):
        """«Yo'nalish fanlari» ro'yxati (akademik.Fan) shu fanga mos turadi; o'qituvchilari saqlanadi."""
        from akademik.models import Fan
        yangi = Fan.objects.filter(yonalish_id=self.yonalish_id, nomi=self.nom)
        if eski and eski[0] and eski != (self.yonalish_id, self.nom) and not yangi.exists():
            Fan.objects.filter(yonalish_id=eski[0], nomi=eski[1]).update(yonalish_id=self.yonalish_id, nomi=self.nom)
        Fan.objects.update_or_create(yonalish_id=self.yonalish_id, nomi=self.nom, defaults={'soat': self.soat})

    @staticmethod
    def _qatorlar(matn):
        return [q.strip() for q in (matn or '').splitlines() if q.strip()]

    @property
    def soat_bolinishi(self):
        """[(nom, soat)] — nazariy/amaliy/ishlab chiqarish/mustaqil ta'lim."""
        d = (self.panel or {}).get('soat') or {}
        nomlar = (('nazariy', 'Nazariy'), ('amaliy', 'Amaliy'), ('ishlab', 'Ishlab chiqarish amaliyoti'), ('mustaqil', "Mustaqil ta'lim"))
        return [(n, d[k]) for k, n in nomlar if d.get(k)]

    @property
    def natijalar_royxati(self):
        return self._qatorlar(self.natijalar)

    @property
    def mavzular_royxati(self):
        return self._qatorlar(self.mavzular)

    @property
    def havolalar_royxati(self):
        """[(nomi, url)] — faqat http(s) havolalar."""
        chiqish = []
        for q in self._qatorlar(self.havolalar):
            nom, _, url = q.rpartition('|')
            url = url.strip()
            if url.lower().startswith(('http://', 'https://')):
                chiqish.append((nom.strip() or url, url))
        return chiqish


# ==========================================================================
# Indikatorning har bir bahosiga biriktiriladigan amaliy topshiriq
# ==========================================================================
def baho_topshirigi_yoli(instance, filename):
    return f"baholash/{instance.fan_id}/{filename}"


class BahoTopshirigi(models.Model):
    fan = models.ForeignKey(KasbFani, verbose_name="Fan", on_delete=models.CASCADE, related_name='baho_topshiriqlari')
    # To'liq modulli fanda — BaholashIndikatori.pk, qolganlarida — panel JSON dagi indikator "id" si
    indikator = models.CharField("Indikator", max_length=60)
    baho = models.PositiveSmallIntegerField("Baho")
    topshiriq = models.TextField("Amaliy topshiriq matni", blank=True)
    fayl = models.FileField(
        "Topshiriq fayli", upload_to=baho_topshirigi_yoli, blank=True, max_length=300,
        validators=[FileExtensionValidator(RUXSAT_ETILGAN_KENGAYTMALAR)],
        help_text="Ruxsat etilgan: " + ", ".join(RUXSAT_ETILGAN_KENGAYTMALAR),
    )
    havola = models.URLField("Havola", max_length=500, blank=True,
                             help_text="Masalan: video yo'riqnoma yoki onlayn topshiriq manzili.")

    class Meta:
        verbose_name = "Baho topshirig'i"
        verbose_name_plural = "Baho topshiriqlari"
        ordering = ['fan', 'indikator', '-baho']
        constraints = [models.UniqueConstraint(fields=['fan', 'indikator', 'baho'], name='baho_topshirigi_yagona')]

    def __str__(self):
        return f"{self.fan} · {self.indikator} · {self.baho}"


@receiver(post_delete, sender=BahoTopshirigi)
def baho_faylini_ochirish(sender, instance, **kwargs):
    if instance.fayl:
        instance.fayl.delete(save=False)


@receiver(pre_save, sender=BahoTopshirigi)
def baho_eski_faylini_ochirish(sender, instance, **kwargs):
    if not instance.pk:
        return
    eski = BahoTopshirigi.objects.filter(pk=instance.pk).first()
    if eski and eski.fayl and eski.fayl.name != (instance.fayl.name if instance.fayl else None):
        eski.fayl.delete(save=False)


def fan_resursi_yoli(instance, filename):
    return f"resurslar/{instance.fan_id}/{filename}"


class FanResursi(models.Model):
    """
    Resurslar markazi: fan → natija → indikator → 7 bo'limdan biriga yuklangan fayl yoki havola.
    Barcha fanlar uchun bir xil. `indikator` — IndikatorM.kalit (BahoTopshirigi bilan bir xil),
    indikatori yo'q natijada — «natija-<raqami>».
    """
    fan = models.ForeignKey(KasbFani, verbose_name="Fan", on_delete=models.CASCADE, related_name='resurslar')
    indikator = models.CharField("Indikator", max_length=60)
    bolim = models.CharField("Bo'lim", max_length=30)
    sarlavha = models.CharField("Sarlavha", max_length=255)
    fayl = models.FileField("Fayl", upload_to=fan_resursi_yoli, blank=True, max_length=300)
    havola = models.URLField("Havola", max_length=500, blank=True)
    yaratilgan = models.DateTimeField("Qo'shilgan", auto_now_add=True)

    kesh_prefiksi = 'f'      # PDF keshi nomi Material keshi bilan to'qnashmasin (courses/korish.py)
    izoh = ''

    class Meta:
        verbose_name = "Fan resursi"
        verbose_name_plural = "Fan resurslari"
        ordering = ['yaratilgan', 'pk']
        indexes = [models.Index(fields=['fan', 'indikator'])]

    def __str__(self):
        return self.sarlavha

    @property
    def kengaytma(self):
        return self.fayl.name.rsplit('.', 1)[-1].lower() if self.fayl and '.' in self.fayl.name else ''

    @property
    def hajm_matn(self):
        from courses.utils import odam_oqiydigan_hajm
        try:
            return odam_oqiydigan_hajm(self.fayl.size) if self.fayl else ''
        except (OSError, ValueError):
            return ''

    @property
    def youtube_id(self):
        from courses.models import Material
        return Material.youtube_id.fget(self)

    def get_turi_display(self):
        from django.utils.translation import gettext
        return gettext("Fayl") if self.fayl else gettext("Havola")
