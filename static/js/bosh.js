/* Bosh sahifa: yo'nalishlarni saralash va navbarda joriy bo'limni belgilash */
(function () {
  'use strict';

  var filtr = document.querySelector('[data-yon-filtr]');
  if (filtr) {
    var tugmalar = filtr.querySelectorAll('button');
    var guruhlar = document.querySelectorAll('[data-guruh]');
    filtr.hidden = false;
    filtr.addEventListener('click', function (e) {
      var tugma = e.target.closest('button');
      if (!tugma) return;
      var tanlangan = tugma.getAttribute('data-filtr');
      tugmalar.forEach(function (t) {
        t.classList.toggle('active', t === tugma);
        t.setAttribute('aria-pressed', t === tugma ? 'true' : 'false');
      });
      guruhlar.forEach(function (g) {
        g.hidden = tanlangan !== '' && g.getAttribute('data-guruh') !== tanlangan;
      });
    });
  }

  var havolalar = document.querySelectorAll('.nav-links a[data-bolim]');
  function belgila() {
    var joriy = 'bosh';
    var engPast = -Infinity; // chegaradan o'tgan bo'limlarning eng pastdagisi
    havolalar.forEach(function (a) {
      var bolim = document.getElementById(a.getAttribute('data-bolim'));
      if (!bolim) return;
      var tepa = bolim.getBoundingClientRect().top;
      if (tepa < window.innerHeight * 0.4 && tepa > engPast) { engPast = tepa; joriy = bolim.id; }
    });
    havolalar.forEach(function (a) {
      a.classList.toggle('active', a.getAttribute('data-bolim') === joriy);
    });
  }
  window.addEventListener('scroll', belgila, { passive: true });
  belgila();
})();
