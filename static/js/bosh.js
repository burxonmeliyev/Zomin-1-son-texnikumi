/* Bosh sahifa: yo'nalishlarni qidirish/saralash, kartochka yorug'ligi, navbarda joriy bo'lim */
(function () {
  'use strict';

  var filtr = document.querySelector('[data-yon-filtr]');
  var qidiruv = document.querySelector('[data-yon-qidiruv]');
  if (filtr && qidiruv) {
    var maydon = qidiruv.querySelector('input');
    var tugmalar = filtr.querySelectorAll('button');
    var guruhlar = document.querySelectorAll('[data-guruh]');
    var yoq = document.querySelector('[data-yon-bosh]');
    var tanlangan = '';

    // o' / o‘ / o’ bir xil hisoblansin
    var tekis = function (s) { return s.toLowerCase().replace(/[\u2018\u2019\u02BB\u02BC`]/g, "'").trim(); };

    var saralash = function () {
      var soz = tekis(maydon.value);
      var jami = 0;
      guruhlar.forEach(function (g) {
        var mosGuruh = tanlangan === '' || g.getAttribute('data-guruh') === tanlangan;
        var soni = 0;
        g.querySelectorAll('[data-yon]').forEach(function (k) {
          var mos = mosGuruh && tekis(k.querySelector('.yon-nom').textContent).indexOf(soz) !== -1;
          k.hidden = !mos;
          if (mos) { soni += 1; k.classList.add('is-visible'); }
        });
        g.hidden = soni === 0;
        jami += soni;
      });
      yoq.hidden = jami !== 0;
    };

    filtr.hidden = false;
    qidiruv.hidden = false;
    maydon.addEventListener('input', saralash);
    filtr.addEventListener('click', function (e) {
      var tugma = e.target.closest('button');
      if (!tugma) return;
      tanlangan = tugma.getAttribute('data-filtr');
      tugmalar.forEach(function (t) {
        t.classList.toggle('active', t === tugma);
        t.setAttribute('aria-pressed', t === tugma ? 'true' : 'false');
      });
      saralash();
    });
  }

  // Sichqoncha ortidan yuradigan yorug'lik
  document.querySelectorAll('[data-yon]').forEach(function (k) {
    k.addEventListener('pointermove', function (e) {
      var r = k.getBoundingClientRect();
      k.style.setProperty('--mx', (e.clientX - r.left) + 'px');
      k.style.setProperty('--my', (e.clientY - r.top) + 'px');
      if (e.pointerType === 'mouse') {
        // 3D egilish
        k.style.setProperty('--ry', ((e.clientX - r.left) / r.width - 0.5) * 9 + 'deg');
        k.style.setProperty('--rx', (0.5 - (e.clientY - r.top) / r.height) * 9 + 'deg');
      }
    });
    k.addEventListener('pointerleave', function () {
      k.style.removeProperty('--rx');
      k.style.removeProperty('--ry');
    });
  });

  // Banner: yo'nalish nomlari harfma-harf yoziladi
  var yozuv = document.querySelector('[data-yozuv]');
  var nomlar = Array.prototype.map.call(document.querySelectorAll('[data-yon] .yon-nom'), function (n) {
    return n.textContent.trim();
  });
  if (yozuv && nomlar.length) {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      yozuv.textContent = nomlar[0];
    } else {
      var i = 0, uzunlik = 0, ochirish = false;
      (function qadam() {
        uzunlik += ochirish ? -1 : 1;
        yozuv.textContent = nomlar[i].slice(0, uzunlik);
        var kutish = ochirish ? 25 : 55;
        if (!ochirish && uzunlik >= nomlar[i].length) { ochirish = true; kutish = 1800; }
        else if (ochirish && uzunlik <= 0) { ochirish = false; i = (i + 1) % nomlar.length; kutish = 300; }
        window.setTimeout(qadam, kutish);
      })();
    }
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
    // sahifa oxirida aloqa bo'limi ekran tepasiga yetmaydi
    if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) joriy = 'aloqa';
    havolalar.forEach(function (a) {
      a.classList.toggle('active', a.getAttribute('data-bolim') === joriy);
    });
  }
  if (document.getElementById('bosh')) {
    window.addEventListener('scroll', belgila, { passive: true });
    belgila();
  }
})();
