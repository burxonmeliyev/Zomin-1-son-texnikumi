/* ==========================================================================
   Kirish / ro'yxatdan o'tish sahifalari:
   - rolga qarab maydonlarni ko'rsatish (talaba: guruh, kurs; o'qituvchi: lavozim)
   - parolni ko'rsatish / yashirish
   ========================================================================== */
(function () {
  'use strict';

  /* Rolga qarab bloklar */
  document.querySelectorAll('[data-role-form]').forEach(function (form) {
    var radios = form.querySelectorAll('input[name="rol"]');
    var bloklar = form.querySelectorAll('[data-rol-blok]');
    function yangila() {
      var tanlangan = form.querySelector('input[name="rol"]:checked');
      var rol = tanlangan ? tanlangan.value : 'talaba';
      bloklar.forEach(function (b) {
        var korinadi = b.getAttribute('data-rol-blok').split(' ').indexOf(rol) !== -1;
        b.hidden = !korinadi;
        b.querySelectorAll('input, select, textarea').forEach(function (el) { el.disabled = !korinadi; });
      });
    }
    radios.forEach(function (r) { r.addEventListener('change', yangila); });
    yangila();
  });

  /* Parolni ko'rsatish */
  document.querySelectorAll('[data-password-toggle]').forEach(function (btn) {
    var input = btn.parentElement.querySelector('input');
    if (!input) return;
    btn.addEventListener('click', function () {
      var ochiq = input.type === 'text';
      input.type = ochiq ? 'password' : 'text';
      var matn = ochiq ? (btn.getAttribute('data-label-show') || "Parolni ko'rsatish")
                       : (btn.getAttribute('data-label-hide') || 'Parolni yashirish');
      btn.setAttribute('aria-label', matn);
      btn.setAttribute('title', matn);
      btn.innerHTML = '<i class="bi ' + (ochiq ? 'bi-eye' : 'bi-eye-slash') + '" aria-hidden="true"></i>';
    });
  });
})();
