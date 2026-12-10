from django import forms

from accounts.forms import BootstrapMixin
from courses.widgets import BoyMatnWidget

from .models import BlogPost, KasbFani, Oqituvchi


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
        fields = ['nom', 'soat', 'tartib', 'faol', 'modul_ulangan', 'tavsif', 'natijalar', 'mavzular', 'havolalar']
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
        self._bootstrap()


class OqituvchiFanForm(KasbFaniForm):
    """O'qituvchi paneli: modulni ulash sozlamasi faqat admin panelda."""

    class Meta(KasbFaniForm.Meta):
        fields = [f for f in KasbFaniForm.Meta.fields if f != 'modul_ulangan']
