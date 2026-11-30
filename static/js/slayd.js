/* ==========================================================================
   Bosh sahifa: o'qituvchilar karuseli (kutubxonasiz, oflayn)
   - doim, to'xtovsiz aylanadi: oxiridan keyin boshiga sakramaydi — lenta
     nusxalar orqali uzluksiz davom etadi
   - ekranga qarab 1 / 2 / 3 / 4 ta kartochka (CSS --per-max)
   - strelkalar, nuqtalar, klaviatura (← →), barmoq bilan surish — qo'lda
     o'tkazilgandan keyin ham aylanish davom etadi
   ========================================================================== */
(function () {
  'use strict';

  var KECHIKISH = 4000;   // ms — har bir qadam orasidagi vaqt
  var OTISH = 800;        // ms — surilish animatsiyasi (CSS .team-track bilan bir xil)

  document.querySelectorAll('[data-slider]').forEach(function (slider) {
    var track = slider.querySelector('[data-slider-track]');
    var asl = Array.prototype.slice.call(slider.querySelectorAll('[data-slide]'));
    var nuqtalar = slider.querySelector('[data-slider-dots]');
    var boshqaruv = slider.querySelector('[data-slider-controls]');
    var N = asl.length;
    if (!track || !N) return;

    var slaydlar = asl.slice();     // asl + nusxalar
    var joriy = 0, per = 1, taymer = null, band = false;

    function perMax() {
      var v = parseInt(getComputedStyle(slider).getPropertyValue('--per-max'), 10);
      return isNaN(v) || v < 1 ? 1 : v;
    }

    // Ko'rinadigan kartochkalar soni: o'qituvchilar kam bo'lsa ham aylanish
    // sezilishi uchun bittasi doim ekrandan tashqarida turadi.
    function perHisobla() {
      return N > perMax() ? perMax() : Math.max(1, N - 1);
    }

    // Lenta: aslidagi slaydlar + uzluksiz aylanish uchun yetarli nusxa
    function nusxalarniQur() {
      slaydlar.slice(N).forEach(function (s) { s.remove(); });
      slaydlar = asl.slice();
      var kerak = N + per;                       // [0..N) + keyingi «per» ta
      for (var k = 0; slaydlar.length < kerak; k++) {
        var n = asl[k % N].cloneNode(true);
        n.setAttribute('aria-hidden', 'true');
        n.setAttribute('data-nusxa', '');
        n.removeAttribute('aria-roledescription');
        n.querySelectorAll('img').forEach(function (img) { img.alt = ''; img.loading = 'eager'; });
        track.appendChild(n);
        slaydlar.push(n);
      }
    }

    function nuqtalarniQur() {
      nuqtalar.innerHTML = '';
      asl.forEach(function (s, i) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'team-dot';
        b.setAttribute('aria-label', (i + 1) + ' / ' + N);
        b.appendChild(document.createElement('span'));
        b.addEventListener('click', function () { bor(i); qayta(); });
        nuqtalar.appendChild(b);
      });
    }

    function chiz(animatsiyasiz) {
      slider.classList.toggle('is-snap', !!animatsiyasiz);
      track.style.transform = 'translate3d(' + (-joriy * 100 / per) + '%, 0, 0)';
      slaydlar.forEach(function (s, i) {
        var korinadi = i >= joriy && i < joriy + per;
        s.classList.toggle('is-active', korinadi);
        if (!s.hasAttribute('data-nusxa')) s.setAttribute('aria-hidden', korinadi ? 'false' : 'true');
        s.style.setProperty('--i', korinadi ? (i - joriy) : 0);
      });
      var faol = joriy % N;
      Array.prototype.forEach.call(nuqtalar.children, function (d, i) {
        d.classList.toggle('is-active', i === faol);
        d.setAttribute('aria-current', i === faol ? 'true' : 'false');
        var chiziq = d.firstChild;               // progress animatsiyasini qayta boshlash
        chiziq.style.animation = 'none';
        void chiziq.offsetWidth;
        chiziq.style.animation = '';
      });
      if (animatsiyasiz) {
        void track.offsetWidth;                  // reflow — keyin animatsiyalarni qaytarish
        slider.classList.remove('is-snap');
      }
    }

    // Nusxa to'plamiga o'tib ketgan bo'lsak — ko'rinishi bir xil asl joyga sakrash
    function moslashtir() {
      if (joriy >= N) { joriy -= N; chiz(true); }
      band = false;
    }

    function bor(n) {
      if (band) return;
      if (n < 0) {                               // orqaga: avval nusxa joyiga sakrab, keyin suriladi
        joriy += N;
        chiz(true);
        n += N;
      }
      band = true;
      joriy = n;
      chiz(false);
      setTimeout(moslashtir, OTISH + 30);
    }

    function qayta() {
      clearInterval(taymer);
      if (N > 1) taymer = setInterval(function () { bor(joriy + 1); }, KECHIKISH);
    }

    function moslash() {
      var yangi = perHisobla();
      if (yangi !== per || slaydlar.length === N) {
        per = yangi;
        slider.style.setProperty('--per', per);
        joriy = joriy % N;
        nusxalarniQur();
      }
      boshqaruv.hidden = N < 2;
      slider.classList.toggle('is-static', N < 2);
      chiz(true);
    }

    slider.querySelector('[data-slider-prev]').addEventListener('click', function () { bor(joriy - 1); qayta(); });
    slider.querySelector('[data-slider-next]').addEventListener('click', function () { bor(joriy + 1); qayta(); });
    slider.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft') { bor(joriy - 1); qayta(); e.preventDefault(); }
      if (e.key === 'ArrowRight') { bor(joriy + 1); qayta(); e.preventDefault(); }
    });

    var boshX = null, boshY = null;
    track.addEventListener('pointerdown', function (e) { boshX = e.clientX; boshY = e.clientY; });
    window.addEventListener('pointerup', function (e) {
      if (boshX === null) return;
      var dx = e.clientX - boshX, dy = e.clientY - boshY;
      boshX = null;
      if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) { bor(joriy + (dx < 0 ? 1 : -1)); qayta(); }
    });

    var kutish;
    window.addEventListener('resize', function () { clearTimeout(kutish); kutish = setTimeout(moslash, 120); });
    slider.style.setProperty('--kechikish', KECHIKISH + 'ms');
    nuqtalarniQur();
    moslash();
    qayta();
  });
})();
