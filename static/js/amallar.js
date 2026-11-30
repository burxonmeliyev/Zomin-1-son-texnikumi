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
