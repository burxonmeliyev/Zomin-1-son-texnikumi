from .ruxsatlar import adminmi, foydalanuvchi_ruxsatlari, panelga_kira_oladi


def admin_huquqlari(request):
    """Shablonlar uchun: {% if 'zaxira' in sa_ruxsat %} ..."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {'sa_ruxsat': frozenset(), 'sa_panel': False, 'sa_admin': False}
    return {
        'sa_ruxsat': foydalanuvchi_ruxsatlari(user),
        'sa_panel': panelga_kira_oladi(user),
        'sa_admin': adminmi(user),
    }
