from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect, render
from django.urls import reverse

from core.models import SaytMalumoti
from django.views.decorators.http import require_http_methods

from courses.models import ImtihonTalabi, OqitishNatijasi
from courses.statistika import tayyorlik_hisoboti

from .forms import ParolForm, ProfilForm, RolliKirishForm, RoyxatForm
from .models import Profil
from .permissions import profil_olish
from django.utils.translation import gettext_lazy as _


class KirishView(auth_views.LoginView):
    template_name = 'accounts/kirish.html'
    authentication_form = RolliKirishForm
    redirect_authenticated_user = True

    def get_initial(self):
        initial = super().get_initial()
        if self.request.GET.get('rol') in Profil.Rol.values:
            initial['rol'] = self.request.GET['rol']
        return initial

    def form_valid(self, form):
        javob = super().form_valid(form)
        profil = profil_olish(form.get_user())
        messages.success(self.request, _("Xush kelibsiz, %(ism)s!") % {'ism': profil.user.first_name or profil.user.username})
        return javob

    def get_success_url(self):
        url = self.get_redirect_url()
        if url:
            return url
        from superadmin.ruxsatlar import panelga_kira_oladi
        if panelga_kira_oladi(self.request.user):
            return reverse('superadmin:bosh')
        return super().get_success_url()


class ChiqishView(auth_views.LogoutView):
    """Faqat POST orqali chiqish (CSRF himoyasi bilan)."""

    def post(self, request, *args, **kwargs):
        javob = super().post(request, *args, **kwargs)
        messages.info(request, _("Tizimdan chiqdingiz."))
        return javob


@require_http_methods(['GET', 'POST'])
def royxatdan_otish(request):
    if request.user.is_authenticated:
        return redirect('accounts:kabinet')
    if not SaytMalumoti.load().royxatdan_otish_ochiq:
        messages.info(request, _("Ro'yxatdan o'tish vaqtincha yopilgan. Hisob ochish uchun administratorga murojaat qiling."))
        return redirect('accounts:kirish')

    initial = {}
    if request.GET.get('rol') in Profil.Rol.values:
        initial['rol'] = request.GET['rol']

    from core.xavfsizlik import royxat_cheklovi_oshdimi, royxat_hisobla

    form = RoyxatForm(request.POST or None, initial=initial)
    if request.method == 'POST' and royxat_cheklovi_oshdimi(request):
        messages.error(request, _("Bu tarmoqdan juda ko'p hisob ochildi. Birozdan keyin qayta urinib ko'ring."))
        return render(request, 'accounts/royxat.html', {'form': form}, status=429)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        royxat_hisobla(request)
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        user.profil.refresh_from_db()
        if user.profil.talabami:
            messages.success(request, _("Ro'yxatdan muvaffaqiyatli o'tdingiz. Xush kelibsiz!"))
        elif user.profil.tasdiqlangan:
            messages.success(request, _("Ro'yxatdan o'tdingiz. O'qituvchi paneli sizga ochiq — dasturni to'ldirishni boshlashingiz mumkin."))
            return redirect('panel:bosh')
        else:
            messages.warning(
                request,
                _("Hisobingiz yaratildi. O'qituvchi huquqlari administrator tasdiqlagandan keyin faollashadi."),
            )
        if user.profil.talabami and user.profil.joriy_yonalish is None:
            return redirect('talaba:yonalish')
        from core.xavfsizlik import xavfsiz_yol
        from telegram_bot import sozlama as telegram
        if telegram.yoqilgan() and not request.GET.get('next'):
            return redirect('telegram_bot:ulash')       # har bir yangi hisobga botni ulash taklif qilinadi
        return redirect(xavfsiz_yol(request, request.GET.get('next', ''), reverse('accounts:kabinet')))
    return render(request, 'accounts/royxat.html', {'form': form})


@login_required
def kabinet(request):
    profil = profil_olish(request.user)
    hisobot = tayyorlik_hisoboti()
    natijalar = OqitishNatijasi.objects.annotate(ind_soni=Count('indikatorlar', distinct=True))
    context = {'profil': profil, 'hisobot': hisobot, 'natijalar': natijalar}
    if profil.oqituvchimi:
        context['imtihon_soni'] = ImtihonTalabi.objects.count()
        return render(request, 'accounts/kabinet_oqituvchi.html', context)
    from talaba.views import bosh_konteksti
    context.update(bosh_konteksti(request.user))
    return render(request, 'accounts/kabinet_talaba.html', context)


@login_required
@require_http_methods(['GET', 'POST'])
def profil_tahrirlash(request):
    profil = profil_olish(request.user)
    form = ProfilForm(request.POST or None, instance=profil)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, _("Profil ma'lumotlari saqlandi."))
        return redirect('accounts:kabinet')
    return render(request, 'accounts/profil.html', {'form': form, 'profil': profil})


@login_required
@require_http_methods(['GET', 'POST'])
def parol_almashtirish(request):
    form = ParolForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)      # tizimdan chiqarib yubormasligi uchun
        messages.success(request, _("Parol muvaffaqiyatli almashtirildi."))
        return redirect('accounts:kabinet')
    return render(request, 'accounts/parol.html', {'form': form, 'profil': profil_olish(request.user)})
