"""Blog postlarini kim boshqara oladi: super admin yoki «blog» ruxsati berilgan admin."""

BLOG_RUXSATI = 'blog'


def blog_boshqara_oladi(user):
    from superadmin.ruxsatlar import foydalanuvchi_ruxsatlari
    return bool(user.is_authenticated and (user.is_superuser or BLOG_RUXSATI in foydalanuvchi_ruxsatlari(user)))
