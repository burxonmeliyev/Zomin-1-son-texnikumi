"""
Moslashtirilgan admin panel (RTR boshqaruv paneli):
  * bosh sahifada statistika, tezkor amallar va yangi foydalanuvchilar;
  * bo'limlar va modellar mantiqiy tartibda;
  * sayt uslubidagi ko'rinish (templates/admin/base_site.html, static/css/admin.css).
"""

from django.contrib import admin
from django.contrib.admin.apps import AdminConfig

# Bo'limlar tartibi (app_label -> o'rin)
ILOVALAR_TARTIBI = ['core', 'courses', 'accounts', 'auth']

# Bo'lim ichidagi modellar tartibi
MODELLAR_TARTIBI = {
    'courses': ['Modul', 'OqitishNatijasi', 'BaholashIndikatori', 'BaholashKriteriyasi',
                'Mavzu', 'Material', 'ImtihonTalabi', 'Adabiyot'],
    'accounts': ['Profil'],
    'auth': ['User', 'Group'],
}

# Bo'lim ikonkalari (Bootstrap Icons)
ILOVA_IKONKALARI = {
    'core': 'bi-sliders', 'courses': 'bi-journal-bookmark', 'accounts': 'bi-people', 'auth': 'bi-shield-lock',
}


class RTRAdminSite(admin.AdminSite):
    site_header = "RTR boshqaruv paneli"
    site_title = "RTR LMS"
    index_title = "Boshqaruv"
    index_template = 'admin/rtr_index.html'

    def get_app_list(self, request, app_label=None):
        ilovalar = super().get_app_list(request, app_label)

        def ilova_orni(a):
            label = a['app_label']
            return ILOVALAR_TARTIBI.index(label) if label in ILOVALAR_TARTIBI else len(ILOVALAR_TARTIBI)

        ilovalar.sort(key=ilova_orni)
        for a in ilovalar:
            a['ikonka'] = ILOVA_IKONKALARI.get(a['app_label'], 'bi-folder')
            tartib = MODELLAR_TARTIBI.get(a['app_label'])
            if tartib:
                a['models'].sort(key=lambda m: tartib.index(m['object_name'])
                                 if m['object_name'] in tartib else len(tartib))
        return ilovalar

    def index(self, request, extra_context=None):
        # Statistika faqat administrator uchun (o'qituvchilar o'qituvchi panelidan foydalanadi)
        dashboard = self._dashboard() if request.user.is_superuser else None
        extra_context = {**(extra_context or {}), 'dashboard': dashboard}
        return super().index(request, extra_context)

    @staticmethod
    def _dashboard():
        from django.contrib.auth import get_user_model
        from django.db import DatabaseError

        from accounts.models import Profil
        from core.models import SaytMalumoti
        from courses.models import Modul
        from courses.statistika import tayyorlik_hisoboti

        try:
            User = get_user_model()
            profillar = Profil.objects.select_related('user')
            return {
                'talabalar': profillar.filter(rol=Profil.Rol.TALABA).count(),
                'oqituvchilar': profillar.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=True).count(),
                'kutayotganlar': profillar.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=False).count(),
                'foydalanuvchilar': User.objects.count(),
                'yangilar': profillar.order_by('-yaratilgan')[:8],
                'hisobot': tayyorlik_hisoboti(),
                'modul': Modul.joriy(),
                'avto_tasdiq': SaytMalumoti.load().oqituvchi_avto_tasdiq,
            }
        except DatabaseError:
            return None


class RTRAdminConfig(AdminConfig):
    default_site = 'config.admin.RTRAdminSite'
