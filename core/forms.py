from django import forms

from accounts.forms import BootstrapMixin
from courses.widgets import BoyMatnWidget

from .models import BlogPost, KasbFani, Oqituvchi
from .yonalish import asosiy_yonalish
from akademik.models import MAKS_FAN, Yonalish


class BlogPostForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = BlogPost
        fields = ['sarlavha', 'slug', 'qisqacha', 'rasm', 'holati', 'chop_sanasi', 'matn']
        widgets = {
            'qisqacha': forms.Textarea(attrs={'rows': 3, 'maxlength': 400}),
            'chop_sanasi': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'rasm': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
            'matn': BoyMatnWidget(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['sarlavha'].widget.attrs['placeholder'] = "Masalan: Yangi o'quv yili boshlandi"
        self._bootstrap()


class OqituvchiForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Oqituvchi
        fields = ['fish', 'lavozim', 'rasm', 'fan', 'tajriba', 'tartib', 'faol']
        widgets = {'rasm': forms.ClearableFileInput(attrs={'accept': 'image/*'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['fish'].widget.attrs['placeholder'] = "Masalan: Karimov Jasur Anvarovich"
        self._bootstrap()


class KasbFaniForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = KasbFani
        fields = ['yonalish', 'nom', 'soat', 'tartib', 'faol', 'modul_ulangan', 'tavsif', 'natijalar', 'mavzular', 'havolalar']
        widgets = {
            'tavsif': BoyMatnWidget(),
            'natijalar': forms.Textarea(attrs={'rows': 5}),
            'mavzular': forms.Textarea(attrs={'rows': 6}),
            'havolalar': forms.Textarea(attrs={'rows': 4, 'placeholder': "Taqdimot | https://example.com/fayl.pdf"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['nom'].widget.attrs['placeholder'] = "Masalan: Axborot texnologiyalari"
        # Ishchi dasturi yuklangan fanda natija va mavzular shu ma'lumotdan olinadi — matn maydonlari ta'sir qilmaydi
        panel = self.instance.panel or {}
        for maydon in ('natijalar', 'mavzular'):
            if panel.get(maydon) and maydon in self.fields:
                self.fields[maydon].help_text = ("Bu fanda ular ishchi dasturdan olingan: saytda o'zgartirish uchun "
                                                 "bosh sahifadagi fan panelidan foydalaning.")
                self.fields[maydon].disabled = True
        self.fields['yonalish'].empty_label = "— yo'nalishni tanlang —"
        if not self.instance.pk:
            self.initial.setdefault('yonalish', asosiy_yonalish(Yonalish.objects.all()))
        self._bootstrap()

    def clean(self):
        d = super().clean()
        y = d.get('yonalish') or asosiy_yonalish(Yonalish.objects.all())
        d['yonalish'] = y
        if y and y.kasb_fanlari.exclude(pk=self.instance.pk).count() >= MAKS_FAN:
            self.add_error('yonalish', f"Bu yo'nalishda {MAKS_FAN} ta fan bor — bundan ko'p qo'shilmaydi.")
        return d


class OqituvchiFanForm(KasbFaniForm):
    """O'qituvchi paneli: modulni ulash sozlamasi faqat admin panelda."""

    class Meta(KasbFaniForm.Meta):
        # natija va mavzular alohida sahifada (panel → fan tarkibi) qo'shiladi
        fields = [f for f in KasbFaniForm.Meta.fields if f not in ('modul_ulangan', 'natijalar', 'mavzular')]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None and not user.is_superuser:       # faqat o'ziga biriktirilgan yo'nalishlar
            self.fields['yonalish'].queryset = Yonalish.objects.filter(oqituvchilar=user, faol=True)
            self.fields['yonalish'].required = True
