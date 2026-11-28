from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def superadmin_kerak(view):
    """Faqat super admin (is_superuser) uchun."""
    @login_required
    @wraps(view)
    def ichki(request, *args, **kwargs):
        if not request.user.is_superuser:
            messages.error(request, "Super admin paneli faqat administrator uchun.")
            return redirect('accounts:kabinet')
        return view(request, *args, **kwargs)
    return ichki
