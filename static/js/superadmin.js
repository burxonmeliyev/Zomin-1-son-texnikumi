/* Super admin paneli: ommaviy belgilash, parol rejimi, nusxa olish */
(function () {
  'use strict';

  /* Hammasini belgilash va belgilanganlar soni */
  var form = document.getElementById('bulkForm');
  if (form) {
    var hammasi = form.querySelector('[data-check-all]');
    var belgilar = form.querySelectorAll('[data-check]');
    var soni = form.querySelector('[data-bulk-count]');
    var yangila = function () {
      var n = form.querySelectorAll('[data-check]:checked').length;
      if (soni) soni.textContent = String(n);
      if (hammasi) hammasi.checked = n > 0 && n === belgilar.length;
    };
    if (hammasi) hammasi.addEventListener('change', function () {
      belgilar.forEach(function (c) { c.checked = hammasi.checked; });
      yangila();
    });
    belgilar.forEach(function (c) { c.addEventListener('change', yangila); });
    form.addEventListener('submit', function (e) {
      var amal = form.querySelector('select[name="amal"]');
      if (e.submitter && !e.submitter.hasAttribute('data-bulk-submit')) return;
      if (amal && amal.value === 'ochirish') {
        var n = form.querySelectorAll('[data-check]:checked').length;
        if (!window.confirm(n + " ta foydalanuvchi butunlay o'chirilsinmi? Bu amalni qaytarib bo'lmaydi.")) e.preventDefault();
      }
    });
    yangila();
  }

  /* Parol: tasodifiy / qo'lda */
  document.querySelectorAll('[data-password-mode]').forEach(function (f) {
    var belgi = f.querySelector('input[name="tasodifiy"]');
    var blok = f.querySelector('[data-manual-password]');
    if (!belgi || !blok) return;
    var yangila = function () { blok.hidden = belgi.checked; };
    belgi.addEventListener('change', yangila);
    yangila();
  });

  /* Nusxa olish */
  document.querySelectorAll('[data-copy]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var el = document.querySelector(btn.getAttribute('data-copy'));
      if (!el) return;
      var matn = el.textContent.trim();
      var tayyor = function () { btn.innerHTML = '<i class="bi bi-check2" aria-hidden="true"></i> Nusxalandi'; };
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(matn).then(tayyor);
      } else {
        var r = document.createRange(); r.selectNodeContents(el);
        var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
        try { document.execCommand('copy'); tayyor(); } catch (e) {}
      }
    });
  });
})();
