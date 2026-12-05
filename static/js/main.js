/* ==========================================================================
   RTR LMS — asosiy skript (tashqi kutubxonasiz)
   - Yorug'/qorong'i rejim (localStorage + tizim sozlamasi)
   - Header skroll holati, "Yuqoriga" tugmasi
   - Skroll animatsiyalari (IntersectionObserver, bir marta)
   - Statistika hisoblagichi (counter)
   - Sahifa ichida silliq skroll
   ========================================================================== */
(function () {
  'use strict';

  var root = document.documentElement;
  var THEME_KEY = 'rtr-theme';
  var reduceMotion = window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- 1. Mavzu (theme) ---------- */
  function readTheme() {
    try { return localStorage.getItem(THEME_KEY); } catch (e) { return null; }
  }
  function saveTheme(value) {
    try { localStorage.setItem(THEME_KEY, value); } catch (e) { /* e'tiborsiz */ }
  }
  function systemTheme() {
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches
      ? 'dark' : 'light';
  }
  function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    root.setAttribute('data-bs-theme', theme);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#0A1120' : '#FFFFFF');
    document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
      var label = theme === 'dark'
        ? (btn.getAttribute('data-label-light') || "Yorug' rejimga o'tish")
        : (btn.getAttribute('data-label-dark') || "Qorong'i rejimga o'tish");
      btn.setAttribute('aria-label', label);
      btn.setAttribute('title', label);
      btn.setAttribute('aria-pressed', theme === 'dark' ? 'true' : 'false');
    });
  }

  var stored = readTheme();
  applyTheme(stored === 'light' || stored === 'dark' ? stored : systemTheme());

  document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyTheme(next);
      saveTheme(next);
    });
  });

  // Foydalanuvchi o'zi tanlamagan bo'lsa — tizim o'zgarishini kuzatamiz
  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-color-scheme: dark)');
    var onSystemChange = function (e) {
      if (!readTheme()) applyTheme(e.matches ? 'dark' : 'light');
    };
    if (mq.addEventListener) mq.addEventListener('change', onSystemChange);
    else if (mq.addListener) mq.addListener(onSystemChange);
  }

  /* ---------- 2. Header va "Yuqoriga" tugmasi ---------- */
  var header = document.getElementById('siteHeader');
  var backTop = document.getElementById('backToTop');
  var progress = document.getElementById('scrollProgress');
  var ticking = false;

  function onScroll() {
    var y = window.scrollY || window.pageYOffset;
    if (header) header.classList.toggle('is-scrolled', y > 20);
    if (backTop) backTop.classList.toggle('is-visible', y > 500);
    if (progress) {
      var max = document.documentElement.scrollHeight - window.innerHeight;
      progress.style.setProperty('--p', max > 0 ? Math.min(y / max, 1).toFixed(4) : '0');
    }
    ticking = false;
  }
  window.addEventListener('scroll', function () {
    if (!ticking) { window.requestAnimationFrame(onScroll); ticking = true; }
  }, { passive: true });
  onScroll();

  if (backTop) {
    backTop.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
    });
  }

  /* ---------- 3. Statistika hisoblagichi ---------- */
  function runCounter(el) {
    var target = parseInt(el.getAttribute('data-count'), 10) || 0;
    if (reduceMotion || target === 0) { el.textContent = String(target); return; }
    var duration = 1600;
    var start = null;
    function step(ts) {
      if (start === null) start = ts;
      var p = Math.min((ts - start) / duration, 1);
      var eased = 1 - Math.pow(1 - p, 3); // easeOutCubic
      el.textContent = String(Math.round(target * eased));
      if (p < 1) window.requestAnimationFrame(step);
    }
    window.requestAnimationFrame(step);
  }

  /* ---------- 4. Skroll animatsiyalari ---------- */
  var animated = document.querySelectorAll('[data-animate]');
  var counters = document.querySelectorAll('[data-count]');

  if (!('IntersectionObserver' in window)) {
    animated.forEach(function (el) { el.classList.add('is-visible'); });
    counters.forEach(runCounter);
  } else {
    var revealObserver = new IntersectionObserver(function (entries, obs) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          obs.unobserve(entry.target); // faqat bir marta
        }
      });
    }, { threshold: 0.15, rootMargin: '0px 0px -40px 0px' });
    animated.forEach(function (el) { revealObserver.observe(el); });

    var counterObserver = new IntersectionObserver(function (entries, obs) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          runCounter(entry.target);
          obs.unobserve(entry.target);
        }
      });
    }, { threshold: 0.6 });
    counters.forEach(function (el) {
      if (!reduceMotion) el.textContent = '0';
      counterObserver.observe(el);
    });
  }

  /* ---------- 3a. Yon menyuni yig'ish (katta ekranda) ---------- */
  function setRail(on) {
    root.classList.toggle('app-rail', on);
    document.querySelectorAll('[data-rail-toggle]').forEach(function (btn) {
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    try { localStorage.setItem('rtr-rail', on ? '1' : '0'); } catch (e) { /* e'tiborsiz */ }
  }
  document.querySelectorAll('[data-rail-toggle]').forEach(function (btn) {
    btn.setAttribute('aria-pressed', root.classList.contains('app-rail') ? 'true' : 'false');
    btn.addEventListener('click', function () { setRail(!root.classList.contains('app-rail')); });
  });

  /* ---------- 3b. "/" tugmasi — qidiruvga o'tish ---------- */
  var searchInput = document.querySelector('[data-search-input]');
  if (searchInput) {
    document.addEventListener('keydown', function (e) {
      var t = e.target;
      var typing = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable);
      if (e.key === '/' && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        searchInput.focus();
      }
    });
  }

  /* ---------- 4a. Hero sarlavhasi: so'zlar navbat bilan ko'tariladi ---------- */
  document.querySelectorAll('[data-split]').forEach(function (el) {
    var words = el.textContent.trim().split(/\s+/);
    el.textContent = '';
    words.forEach(function (w, i) {
      var outer = document.createElement('span');
      var inner = document.createElement('span');
      outer.className = 'w';
      inner.style.setProperty('--i', i);
      inner.textContent = w;
      outer.appendChild(inner);
      el.appendChild(outer);
      if (i < words.length - 1) el.appendChild(document.createTextNode(' '));
    });
  });

  /* ---------- 4b. Kartochkalarda kursor ortidan yorug'lik ---------- */
  if (!reduceMotion && window.matchMedia && window.matchMedia('(hover: hover)').matches) {
    document.addEventListener('pointermove', function (e) {
      var card = e.target.closest && e.target.closest('.spot');
      if (!card) return;
      var r = card.getBoundingClientRect();
      card.style.setProperty('--mx', (e.clientX - r.left) + 'px');
      card.style.setProperty('--my', (e.clientY - r.top) + 'px');
    }, { passive: true });
  }

  /* ---------- 5. Sahifa ichida silliq skroll ---------- */
  document.addEventListener('click', function (e) {
    var link = e.target.closest && e.target.closest('a[href^="#"]');
    if (!link) return;
    var hash = link.getAttribute('href');
    if (hash === '#') {           // hali tayyor bo'lmagan bo'limlar
      e.preventDefault();
      return;
    }
    var target = document.getElementById(hash.slice(1));
    if (!target) return;
    e.preventDefault();

    // Mobil menyu ochiq bo'lsa — yopamiz
    var openCanvas = document.querySelector('.offcanvas.show');
    if (openCanvas && window.bootstrap) {
      var inst = window.bootstrap.Offcanvas.getInstance(openCanvas);
      if (inst) inst.hide();
    }

    target.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
    if (history.pushState) history.pushState(null, '', hash);
  });
})();

/* Chap menyu: sahifa almashganda aylantirish holati saqlanadi, faol band ko'rinib turadi */
(function () {
  var nav = document.querySelector('.side-col > .panel-side, .side-col > .outcome-nav');
  if (!nav) return;
  var kalit = 'rtr-side:' + (nav.getAttribute('aria-label') || '');
  try {
    var s = sessionStorage.getItem(kalit);
    if (s !== null) nav.scrollTop = parseInt(s, 10) || 0;
  } catch (e) {}
  var faol = nav.querySelector('a.active');
  if (faol) {
    var n = nav.getBoundingClientRect(), f = faol.getBoundingClientRect();
    if (f.top < n.top || f.bottom > n.bottom) nav.scrollTop += f.top - n.top - n.height / 3;
  }
  window.addEventListener('pagehide', function () {
    try { sessionStorage.setItem(kalit, String(nav.scrollTop)); } catch (e) {}
  });
})();
