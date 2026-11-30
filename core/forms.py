from django import forms

from accounts.forms import BootstrapMixin
from courses.widgets import BoyMatnWidget

from .models import BlogPost, Oqituvchi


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
