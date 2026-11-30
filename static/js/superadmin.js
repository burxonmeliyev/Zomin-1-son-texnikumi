/* Super admin paneli: menyu, qidiruv, ommaviy belgilash, parol rejimi, nusxa olish */
(function () {
  'use strict';

  var root = document.documentElement;
  var keng = window.matchMedia('(min-width: 992px)');

  /* ---------- Chap menyu: kompyuterda yig'ish, telefonda ochish ---------- */
  var backdrop = document.querySelector('[data-sa-close]');
  function mobilYop() { root.classList.remove('sa-open'); if (backdrop) backdrop.hidden = true; }
  document.querySelectorAll('[data-sa-toggle]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      if (keng.matches) {
        var yigilgan = root.classList.toggle('sa-collapsed');
        try { localStorage.setItem('sa-yigilgan', yigilgan ? '1' : '0'); } catch (e) {}
      } else {
        var ochiq = root.classList.toggle('sa-open');
        if (backdrop) backdrop.hidden = !ochiq;
      }
    });
  });
  if (backdrop) backdrop.addEventListener('click', mobilYop);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') mobilYop();
    /* "/" — qidiruvga o'tish */
    var t = e.target;
    var yozilmoqda = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable);
    if (e.key === '/' && !yozilmoqda) {
      var q = document.querySelector('[data-sa-search]');
      if (q) { e.preventDefault(); q.focus(); q.select(); }
    }
  });

  /* Faol menyu bandi ko'rinib tursin */
  var faol = document.querySelector('.sa-nav-link.active');
  if (faol && faol.scrollIntoView) faol.scrollIntoView({ block: 'nearest' });

  /* ---------- Filtr tanlanganda darhol qo'llash ---------- */
  document.querySelectorAll('[data-auto-submit]').forEach(function (s) {
    s.addEventListener('change', function () { if (s.form) s.form.submit(); });
  });

  /* ---------- Hammasini belgilash va belgilanganlar soni ---------- */
  var form = document.getElementById('bulkForm');
  if (form) {
    var hammasi = form.querySelector('[data-check-all]');
    var belgilar = form.querySelectorAll('[data-check]');
    var soni = form.querySelector('[data-bulk-count]');
    var panel = form.querySelector('[data-bulk-bar]');
    var yangila = function () {
      var n = form.querySelectorAll('[data-check]:checked').length;
      if (soni) soni.textContent = String(n);
      if (hammasi) hammasi.checked = n > 0 && n === belgilar.length;
      if (panel) panel.classList.toggle('has-selection', n > 0);
      belgilar.forEach(function (c) { var tr = c.closest('tr'); if (tr) tr.classList.toggle('is-selected', c.checked); });
    };
    if (hammasi) hammasi.addEventListener('change', function () {
      belgilar.forEach(function (c) { c.checked = hammasi.checked; });
      yangila();
    });
    belgilar.forEach(function (c) { c.addEventListener('change', yangila); });
    form.addEventListener('submit', function (e) {
      if (e.submitter && !e.submitter.hasAttribute('data-bulk-submit')) return;
      var n = form.querySelectorAll('[data-check]:checked').length;
      var amal = form.querySelector('select[name="amal"]');
      var ochirish = (e.submitter && e.submitter.hasAttribute('data-bulk-delete')) || (amal && amal.value === 'ochirish');
      if (ochirish) {
        if (!n) { e.preventDefault(); return; }
        var nom = (e.submitter && e.submitter.getAttribute('data-bulk-delete')) || 'yozuv';
        if (!window.confirm(n + ' ta ' + nom + " butunlay o'chirilsinmi? Bu amalni qaytarib bo'lmaydi.")) e.preventDefault();
      }
    });
    yangila();
  }

  /* ---------- Parol: tasodifiy / qo'lda ---------- */
  document.querySelectorAll('[data-password-mode]').forEach(function (f) {
    var belgi = f.querySelector('input[name="tasodifiy"]');
    var blok = f.querySelector('[data-manual-password]');
    if (!belgi || !blok) return;
    var yangila = function () { blok.hidden = belgi.checked; };
    belgi.addEventListener('change', yangila);
    yangila();
  });

  /* ---------- Nusxa olish ---------- */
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

  /* ---------- Admin ruxsatlari: hisoblagich, hammasi / tozalash, xulosa ---------- */
  document.querySelectorAll('[data-ruxsatlar]').forEach(function (blok) {
    var belgilar = blok.querySelectorAll('[data-ruxsat]');
    var soni = blok.querySelector('[data-ruxsat-soni]');
    var xulosa = blok.querySelector('[data-ruxsat-xulosa]');
    var royxat = blok.querySelector('[data-ruxsat-royxat]');
    function yangila() {
      var tanlangan = Array.prototype.filter.call(belgilar, function (c) { return c.checked; });
      if (soni) soni.textContent = tanlangan.length;
      if (royxat) {
        royxat.innerHTML = '';
        tanlangan.forEach(function (c) {
          var li = document.createElement('li');
          li.textContent = c.closest('.sa-perm').querySelector('b').textContent;
          royxat.appendChild(li);
        });
      }
      if (xulosa) xulosa.hidden = tanlangan.length === 0;
    }
    function hammasi(holat) {
      belgilar.forEach(function (c) { c.checked = holat; });
      yangila();
      blok.dispatchEvent(new Event('change', { bubbles: true }));
    }
    belgilar.forEach(function (c) { c.addEventListener('change', yangila); });
    var h = blok.querySelector('[data-ruxsat-hammasi]');
    var t = blok.querySelector('[data-ruxsat-tozala]');
    if (h) h.addEventListener('click', function () { hammasi(true); });
    if (t) t.addEventListener('click', function () { hammasi(false); });
    yangila();
  });

  /* ---------- Saqlanmagan o'zgarishlar haqida ogohlantirish ---------- */
  document.querySelectorAll('form.auth-form[method="post"]').forEach(function (f) {
    var ozgardi = false;
    f.addEventListener('input', function () { ozgardi = true; });
    f.addEventListener('change', function () { ozgardi = true; });
    f.addEventListener('submit', function () { ozgardi = false; });
    window.addEventListener('beforeunload', function (e) {
      if (ozgardi) { e.preventDefault(); e.returnValue = ''; }
    });
  });
})();
