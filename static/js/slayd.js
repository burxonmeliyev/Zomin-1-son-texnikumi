/* ==========================================================================
   Bosh sahifa: o'qituvchilar slayd-shousi (kutubxonasiz, oflayn)
   - ekranga qarab 1 / 2 / 3 / 4 ta kartochka (CSS --per)
   - avtomatik aylanish, sichqoncha / fokus / yashirin tabda to'xtaydi
   - tugmalar, nuqtalar (progress bilan), klaviatura (← →), barmoq bilan surish
   - prefers-reduced-motion: avtomatik aylanish o'chiriladi
   ========================================================================== */
(function () {
  'use strict';

  var KECHIKISH = 4500;   // ms — bitta slaydda turish vaqti
  var kamHarakat = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  document.querySelectorAll('[data-slider]').forEach(function (slider) {
    var track = slider.querySelector('[data-slider-track]');
    var slaydlar = Array.prototype.slice.call(slider.querySelectorAll('[data-slide]'));
    var nuqtalar = slider.querySelector('[data-slider-dots]');
    var boshqaruv = slider.querySelector('[data-slider-controls]');
    var tugmaOld = slider.querySelector('[data-slider-prev]');
    var tugmaKey = slider.querySelector('[data-slider-next]');
    var tugmaPlay = slider.querySelector('[data-slider-play]');
    if (!track || !slaydlar.length) return;

    var joriy = 0, per = 1, taymer = null, toxtatilgan = kamHarakat, ustida = false;

    function perOl() {
      var v = parseInt(getComputedStyle(slider).getPropertyValue('--per'), 10);
      return isNaN(v) || v < 1 ? 1 : v;
    }
    function oxirgi() { return Math.max(0, slaydlar.length - per); }

    function nuqtalarniQur() {
      nuqtalar.innerHTML = '';
      for (var i = 0; i <= oxirgi(); i++) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'team-dot';
        b.setAttribute('aria-label', (i + 1) + '-slayd');
        b.innerHTML = '<span></span>';
        b.addEventListener('click', (function (n) { return function () { bor(n, true); }; })(i));
        nuqtalar.appendChild(b);
      }
    }

    function chiz() {
      track.style.transform = 'translate3d(' + (-joriy * 100 / per) + '%, 0, 0)';
      slaydlar.forEach(function (s, i) {
        var korinadi = i >= joriy && i < joriy + per;
        s.classList.toggle('is-active', korinadi);
        s.setAttribute('aria-hidden', korinadi ? 'false' : 'true');
        s.style.setProperty('--i', korinadi ? (i - joriy) : 0);
      });
      Array.prototype.forEach.call(nuqtalar.children, function (d, i) {
        var faol = i === joriy;
        d.classList.toggle('is-active', faol);
        d.setAttribute('aria-current', faol ? 'true' : 'false');
        // progress animatsiyasini qayta boshlash
        var chiziq = d.firstChild;
        chiziq.style.animation = 'none';
        void chiziq.offsetWidth;
        chiziq.style.animation = '';
      });
      slider.classList.toggle('is-paused', toxtatilgan || ustida);
    }

    function bor(n, qolda) {
      var max = oxirgi();
      joriy = n > max ? 0 : n < 0 ? max : n;    // aylana bo'ylab
      chiz();
      if (qolda) qayta();
    }

    function qayta() {
      clearInterval(taymer);
      taymer = null;
      if (!toxtatilgan && !ustida && oxirgi() > 0 && !document.hidden) {
        taymer = setInterval(function () { bor(joriy + 1); }, KECHIKISH);
      }
      slider.classList.toggle('is-paused', toxtatilgan || ustida);
    }

    function moslash() {
      var yangiPer = perOl();
      if (yangiPer !== per || !nuqtalar.children.length) {
        per = yangiPer;
        joriy = Math.min(joriy, oxirgi());
        nuqtalarniQur();
      }
      var kerak = slaydlar.length > per;
      boshqaruv.hidden = !kerak;
      slider.classList.toggle('is-static', !kerak);
      chiz();
      qayta();
    }

    tugmaOld.addEventListener('click', function () { bor(joriy - 1, true); });
    tugmaKey.addEventListener('click', function () { bor(joriy + 1, true); });
    tugmaPlay.addEventListener('click', function () {
      toxtatilgan = !toxtatilgan;
      var matn = toxtatilgan ? "Davom ettirish" : "To'xtatish";
      tugmaPlay.setAttribute('aria-label', matn);
      tugmaPlay.title = matn;
      tugmaPlay.innerHTML = '<i class="bi ' + (toxtatilgan ? 'bi-play-fill' : 'bi-pause-fill') + '" aria-hidden="true"></i>';
      qayta();
    });
    if (kamHarakat) {
      tugmaPlay.innerHTML = '<i class="bi bi-play-fill" aria-hidden="true"></i>';
      tugmaPlay.setAttribute('aria-label', "Davom ettirish");
    }

    // Sichqoncha ustida yoki fokus ichida — to'xtaydi
    slider.addEventListener('mouseenter', function () { ustida = true; qayta(); });
    slider.addEventListener('mouseleave', function () { ustida = false; qayta(); });
    slider.addEventListener('focusin', function () { ustida = true; qayta(); });
    slider.addEventListener('focusout', function (e) {
      if (!slider.contains(e.relatedTarget)) { ustida = false; qayta(); }
    });
    document.addEventListener('visibilitychange', qayta);

    // Klaviatura
    slider.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft') { bor(joriy - 1, true); e.preventDefault(); }
      if (e.key === 'ArrowRight') { bor(joriy + 1, true); e.preventDefault(); }
    });

    // Barmoq / sichqoncha bilan surish
    var boshX = null, boshY = null;
    track.addEventListener('pointerdown', function (e) { boshX = e.clientX; boshY = e.clientY; });
    window.addEventListener('pointerup', function (e) {
      if (boshX === null) return;
      var dx = e.clientX - boshX, dy = e.clientY - boshY;
      boshX = null;
      if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) bor(joriy + (dx < 0 ? 1 : -1), true);
    });

    var kutish;
    window.addEventListener('resize', function () { clearTimeout(kutish); kutish = setTimeout(moslash, 120); });
    slider.style.setProperty('--kechikish', KECHIKISH + 'ms');
    moslash();
  });
})();
