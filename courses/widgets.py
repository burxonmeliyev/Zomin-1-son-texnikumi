from django import forms


class BoyMatnWidget(forms.Textarea):
    """
    Oflayn ishlaydigan oddiy rich text muharrir (tashqi kutubxonasiz).
    Matn HTML ko'rinishida saqlanadi. JS o'chiq bo'lsa — oddiy textarea.
    """

    def __init__(self, attrs=None):
        asosiy = {'class': 'boy-matn', 'rows': 18}
        if attrs:
            asosiy.update(attrs)
        super().__init__(attrs=asosiy)

    class Media:
        css = {'all': ('courses/admin/boy_matn.css',)}
        js = ('courses/admin/boy_matn.js',)
