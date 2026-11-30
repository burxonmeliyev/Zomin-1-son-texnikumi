/* ==========================================================================
   Panel ichida yonma-yon ochish:
   chap menyu joyida qoladi, bosilgan bo'lim o'ng tomonda (sahifani qayta
   yuklamasdan) ochiladi. Manzil satri, "Orqaga" tugmasi va xabarlar ishlaydi.
   JS o'chiq bo'lsa yoki xato bo'lsa — oddiy havola sifatida ochiladi.
   ========================================================================== */
(function () {
  'use strict';

  var side = document.querySelector('.side-col > .panel-side');
  var pane = document.querySelector('[data-pane]');
  if (!side || !pane || !window.fetch || !window.DOMParser || !history.pushState) return;

  // Faqat shu panel ichidagi sahifalar (o'qituvchi paneli yoki super admin)
  var prefiks = location.pathname.indexOf('/superadmin/') === 0 ? '/superadmin/' : '/oqituvchi/';
  var band = false;

  function mosmi(a) {
    if (!a || a.target || a.hasAttribute('download') || a.hasAttribute('data-no-pane')) return false;
    var url;
    try { url = new URL(a.href, location.href); } catch (e) { return false; }
    if (url.origin !== location.origin || url.pathname.indexOf(prefiks) !== 0) return false;
    if (url.pathname === location.pathname && url.search === location.search && url.hash) return false;
    if (/shablon|zaxira/.test(url.pathname)) return false;
    return url;
  }

  var nonceli = document.querySelector('script[nonce]');
  var SAHIFA_NONCE = nonceli ? (nonceli.nonce || nonceli.getAttribute('nonce')) : '';

  function scriptYukla(eski, joy) {
    return new Promise(function (tayyor) {
      var s = document.createElement('script');
      for (var i = 0; i < eski.attributes.length; i++) {
        if (eski.attributes[i].name !== 'nonce') s.setAttribute(eski.attributes[i].name, eski.attributes[i].value);
      }
      if (SAHIFA_NONCE) s.nonce = SAHIFA_NONCE;      // CSP: yangi sahifa nonce'i bu yerda yaroqsiz
      if (eski.src) {
        s.onload = s.onerror = function () { tayyor(); };
        s.src = eski.src;
      } else {
        s.textContent = eski.textContent;
      }
      joy.appendChild(s);
      if (!eski.src) tayyor();
    });
  }

  function ketma(scriptlar, joy) {
    return scriptlar.reduce(function (p, s) { return p.then(function () { return scriptYukla(s, joy); }); }, Promise.resolve());
  }

  function menyuniYangila(yangiSide) {
    if (!yangiSide) return;
    // Foydalanuvchi ochgan daraxt shoxlari va aylantirish joyi saqlanadi
    var ochiq = {};
    side.querySelectorAll('details[data-key]').forEach(function (d) { ochiq[d.getAttribute('data-key')] = d.open; });
    var st = side.scrollTop;
    side.innerHTML = yangiSide.innerHTML;
    side.querySelectorAll('details[data-key]').forEach(function (d) {
      if (ochiq[d.getAttribute('data-key')]) d.open = true;
    });
    side.scrollTop = st;
    var faol = side.querySelector('.side-tree-link.active') || side.querySelector('a.active');
    if (faol) {
      var n = side.getBoundingClientRect(), f = faol.getBoundingClientRect();
      if (f.top < n.top || f.bottom > n.bottom) side.scrollTop += f.top - n.top - n.height / 3;
    }
  }

  function xabarlar(doc) {
    var main = document.querySelector('main');
    document.querySelectorAll('main > .flash-wrap').forEach(function (el) { el.remove(); });
    var yangi = doc.querySelector('main > .flash-wrap');
    if (yangi && main) main.insertBefore(document.importNode(yangi, true), main.firstChild);
  }

  function ochish(href, push) {
    if (band) return;
    band = true;
    pane.classList.add('is-loading');
    pane.setAttribute('aria-busy', 'true');
    fetch(href, { credentials: 'same-origin', headers: { 'X-Pane': '1' } })
      .then(function (r) {
        var turi = r.headers.get('content-type') || '';
        var oxirgi = new URL(r.url, location.href);
        if (turi.indexOf('text/html') === -1 || oxirgi.pathname.indexOf(prefiks) !== 0) throw new Error('to\'liq');
        return r.text().then(function (html) { return { html: html, url: r.url }; });
      })
      .then(function (j) {
        var doc = new DOMParser().parseFromString(j.html, 'text/html');
        var yangiPane = doc.querySelector('[data-pane]');
        var yangiSide = doc.querySelector('.side-col > .panel-side');
        if (!yangiPane || !yangiSide || yangiSide.getAttribute('aria-label') !== side.getAttribute('aria-label')) throw new Error('to\'liq');

        // Yangi sahifaga kerakli CSS (masalan, matn muharriri)
        doc.querySelectorAll('head link[rel="stylesheet"]').forEach(function (l) {
          var h = l.getAttribute('href');
          if (!document.querySelector('head link[href="' + h + '"]')) document.head.appendChild(document.importNode(l, true));
        });

        var bosh = document.querySelector('[data-pane-head]'), yangiBosh = doc.querySelector('[data-pane-head]');
        if (bosh && yangiBosh) bosh.innerHTML = yangiBosh.innerHTML;
        pane.innerHTML = yangiPane.innerHTML;
        menyuniYangila(yangiSide);
        xabarlar(doc);
        document.title = doc.title;
        if (push) history.pushState({ pane: true }, '', j.url);

        // Kontent ichidagi va sahifaga xos skriptlarni qayta ishga tushirish
        var joy = document.querySelector('[data-pane-js]');
        var yangiJs = doc.querySelector('[data-pane-js]');
        if (joy) joy.innerHTML = '';
        var royxat = [];
        pane.querySelectorAll('script').forEach(function (s) { royxat.push(s); s.remove(); });
        if (yangiJs) yangiJs.querySelectorAll('script').forEach(function (s) { royxat.push(s); });
        document.querySelectorAll('script[data-pane-rerun]').forEach(function (s) { royxat.push(s); });
        return ketma(royxat, joy || document.body);
      })
      .then(function () {
        pane.querySelectorAll('[data-animate]').forEach(function (el) { el.classList.add('is-visible'); });
        var top = pane.getBoundingClientRect().top + window.pageYOffset - 100;
        if (window.pageYOffset > top) window.scrollTo({ top: Math.max(top, 0), behavior: 'smooth' });
        var sarlavha = document.querySelector('[data-pane-head] h1');
        if (sarlavha) { sarlavha.setAttribute('tabindex', '-1'); sarlavha.focus({ preventScroll: true }); }
        document.dispatchEvent(new CustomEvent('pane:yuklandi'));
      })
      .catch(function () { window.location.href = href; })
      .then(function () {
        band = false;
        pane.classList.remove('is-loading');
        pane.removeAttribute('aria-busy');
      });
  }

  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest('a');
    if (!a || !(side.contains(a) || pane.contains(a) || document.querySelector('[data-pane-head]').contains(a))) return;
    var url = mosmi(a);
    if (!url) return;
    e.preventDefault();
    ochish(url.href, true);
  });

  history.replaceState({ pane: true }, '', location.href);
  window.addEventListener('popstate', function (e) {
    if (e.state && e.state.pane) ochish(location.href, false);
  });
})();
