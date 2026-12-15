/* Umumiy amallar — inline hodisa atributlari (onclick="...") o'rniga.
   Content-Security-Policy inline JS'ni taqiqlaydi, shuning uchun:
     data-tasdiq="Matn"   — forma yuborish / tugma bosishdan oldin tasdiq so'raladi
     data-avto-yubor      — select/input o'zgarganda forma yuboriladi
     data-flash-yopish    — xabar (flash) yopiladi
   Hodisalar document darajasida ushlanadi: AJAX bilan almashgan kontentda ham ishlaydi. */
(function () {
  'use strict';

  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (f instanceof HTMLFormElement && f.hasAttribute('data-tasdiq') && !window.confirm(f.getAttribute('data-tasdiq'))) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  }, true);

  document.addEventListener('click', function (e) {
    var el = e.target.closest && e.target.closest('[data-tasdiq]:not(form), [data-flash-yopish]');
    if (!el) return;
    if (el.hasAttribute('data-flash-yopish')) {
      if (el.parentElement) el.parentElement.remove();
      return;
    }
    if (!window.confirm(el.getAttribute('data-tasdiq'))) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  }, true);

  document.addEventListener('change', function (e) {
    var el = e.target;
    if (el && el.hasAttribute && el.hasAttribute('data-avto-yubor') && el.form) {
      if (typeof el.form.requestSubmit === 'function') el.form.requestSubmit();
      else el.form.submit();
    }
  });
})();

/* Materialni to'liq ekranda ochish (PPTX, DOCX, PDF, rasm, video, HTML, havola).
     data-tola       — to'liq ekranga chiqadigan oyna
     data-tola-och   — ochish tugmasi (shu karta ichidagi oyna uchun)
     data-tola-chiq  — chiqish tugmasi (Esc ham ishlaydi) */
(function () {
  'use strict';
  var zaxira = null;      // Fullscreen API bo'lmaganda ochilgan oyna
  var ajdodlar = [];

  function tugmalar(ildiz) {
    ildiz.querySelectorAll('[data-tola-och][hidden]').forEach(function (t) {
      var karta = t.closest('.res-item');
      if (karta && karta.querySelector('[data-tola]')) t.hidden = false;
    });
  }

  function zaxiraOch(oyna) {
    zaxira = oyna;
    // transform/overflow'li ota element position: fixed oynani o'z ichiga qamab qo'ymasin
    for (var e = oyna.parentElement; e && e !== document.body; e = e.parentElement) {
      e.classList.add('tola-ajdod');
      ajdodlar.push(e);
    }
    oyna.classList.add('is-tola');
    document.documentElement.classList.add('tola-ochiq');
  }

  function yop() {
    if (document.fullscreenElement) document.exitFullscreen();
    if (!zaxira) return;
    zaxira.classList.remove('is-tola');
    ajdodlar.forEach(function (e) { e.classList.remove('tola-ajdod'); });
    document.documentElement.classList.remove('tola-ochiq');
    zaxira = null;
    ajdodlar = [];
  }

  function och(oyna) {
    var ichki = oyna.querySelector('iframe, video');
    function fokus() { if (ichki) ichki.focus(); }      // klaviatura bilan varaqlash darrov ishlasin
    if (!oyna.requestFullscreen) { zaxiraOch(oyna); fokus(); return; }
    oyna.requestFullscreen().then(fokus, function () { zaxiraOch(oyna); fokus(); });
  }

  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-tola-och], [data-tola-chiq]');
    if (!t) return;
    if (t.hasAttribute('data-tola-chiq')) { yop(); return; }
    var karta = t.closest('.res-item');
    var oyna = karta && karta.querySelector('[data-tola]');
    if (oyna) och(oyna);
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && zaxira) yop(); });

  tugmalar(document);
  // AJAX bilan almashgan kontentdagi tugmalar ham ko'rinsin
  new MutationObserver(function () { tugmalar(document); }).observe(document.body, { childList: true, subtree: true });
})();
