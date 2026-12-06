/* O'quv rejasi: kartalar massivdan yaratiladi (kutubxonasiz) */
(function () {
  'use strict';

  // Ma'lumot — kartalar shu massivdan dinamik yaratiladi
  var fanlar = [
    { n: 1, nom: "Mehnat muhofazasi va texnika xavfsizligi", soat: 40 },
    { n: 2, nom: "Axborot texnologiyalari", soat: 60 },
    { n: 3, nom: "Kompyuter tizimlari", soat: 70, tafsilot: true },
    { n: 4, nom: "Media va axborot savodxonligi", soat: 40 },
    { n: 5, nom: "Elektrotexnika va elektronika", soat: 40 },
    { n: 6, nom: "Elementar dasturlash", soat: 60 },
    { n: 7, nom: "Axborot xavfsizligi", soat: 160 },
    { n: 8, nom: "Kompyuter apparat ta'minoti va IT-servis", soat: 270 },
    { n: 9, nom: "Operatsion tizimlar va server xizmatlari", soat: 260 }
  ];
  var ASOSIY_CHEGARA = 150;   // shundan ko'p soatli fanlar "asosiy" hisoblanadi

  var grid = document.getElementById('planGrid');
  if (!grid) return;
  var qidiruv = document.getElementById('planQidiruv');
  var saralash = document.getElementById('planSaralash');
  var bosh = document.getElementById('planBosh');
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var jami = fanlar.reduce(function (a, f) { return a + f.soat; }, 0);
  var eng = Math.max.apply(null, fanlar.map(function (f) { return f.soat; }));
  var holat = '';   // '' | 'osish' | 'kamayish'

  document.getElementById('planSub').textContent = fanlar.length + ' ta fan · jami ' + jami + ' soat';
  document.getElementById('statSoat').dataset.count = jami;
  document.getElementById('statFan').dataset.count = fanlar.length;

  function pad(n) { return n < 10 ? '0' + n : String(n); }

  // Bitta karta yaratish
  function karta(f) {
    var foiz = Math.round(f.soat / eng * 100);          // eng katta soat = 100%
    var a = document.createElement('article');
    a.className = 'plan-card' + (f.soat > ASOSIY_CHEGARA ? ' plan-card--asosiy' : '');
    a.setAttribute('role', 'listitem');
    a.tabIndex = 0;
    a.dataset.n = f.n;
    a.title = f.tafsilot ? 'Batafsil ochish' : '';
    a.innerHTML =
      (f.soat > ASOSIY_CHEGARA ? '<span class="plan-badge">Asosiy fan</span>' : '') +
      '<span class="plan-raqam" aria-hidden="true">' + pad(f.n) + '</span>' +
      '<h3 class="plan-nom"></h3>' +
      '<p class="plan-soat"><b>' + f.soat + '</b> soat</p>' +
      '<div class="plan-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + foiz + '"' +
      ' aria-label="' + f.soat + ' soat, eng katta fanga nisbatan ' + foiz + '%">' +
      '<span class="plan-bar-fill" data-w="' + foiz + '"></span></div>';
    a.querySelector('.plan-nom').textContent = f.nom;     // xavfsiz matn
    return a;
  }

  var kuzatuvchi = ('IntersectionObserver' in window) ? new IntersectionObserver(function (yozuvlar) {
    yozuvlar.forEach(function (y) {
      if (!y.isIntersecting) return;
      var el = y.target;
      kuzatuvchi.unobserve(el);
      el.style.setProperty('--kech', (el._tartib * 80) + 'ms');       // ketma-ket (stagger)
      el.classList.add('korindi');
      var fill = el.querySelector('.plan-bar-fill');
      setTimeout(function () { fill.style.width = fill.dataset.w + '%'; }, reduced ? 0 : el._tartib * 80 + 200);
    });
  }, { threshold: 0.2 }) : null;

  // Ro'yxatni qidiruv va saralashga qarab qayta chizish
  function chiz() {
    var q = qidiruv.value.trim().toLowerCase();
    var royxat = fanlar.filter(function (f) { return f.nom.toLowerCase().indexOf(q) !== -1; });
    if (holat === 'osish') royxat.sort(function (a, b) { return a.soat - b.soat || a.n - b.n; });
    if (holat === 'kamayish') royxat.sort(function (a, b) { return b.soat - a.soat || a.n - b.n; });

    grid.innerHTML = '';
    bosh.hidden = royxat.length > 0;
    royxat.forEach(function (f, i) {
      var el = karta(f);
      el._tartib = i % 3;
      grid.appendChild(el);
      if (kuzatuvchi && !reduced) kuzatuvchi.observe(el);
      else { el.classList.add('korindi'); el.querySelector('.plan-bar-fill').style.width = (f.soat / eng * 100) + '%'; }
    });
  }

  // Fan bosilganda batafsil qism ochiladi (hozircha faqat tafsiloti bor fanlar uchun)
  var panel = document.getElementById('fanTafsilot');
  var eslatma = document.getElementById('planEslatma');
  function ochish(n) {
    var f = fanlar.filter(function (x) { return x.n === n; })[0];
    if (!f) return;
    if (!f.tafsilot) {
      eslatma.textContent = '«' + f.nom + '» fani materiallari tez orada qo'shiladi.';
      eslatma.hidden = false;
      yopish();
      return;
    }
    eslatma.hidden = true;
    document.getElementById('fanTafsilotNom').textContent = f.nom;
    panel.hidden = false;
    panel.scrollTop = 0;
    document.body.classList.add('fan-ochiq');
    document.getElementById('fanYopish').focus();
  }
  function yopish() { panel.hidden = true; document.body.classList.remove('fan-ochiq'); }
  grid.addEventListener('click', function (e) {
    var k = e.target.closest('.plan-card'); if (k) ochish(+k.dataset.n);
  });
  grid.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    var k = e.target.closest('.plan-card'); if (!k) return;
    e.preventDefault(); ochish(+k.dataset.n);
  });
  document.getElementById('fanYopish').addEventListener('click', function () {
    yopish();
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !panel.hidden) yopish(); });

  qidiruv.addEventListener('input', chiz);
  saralash.addEventListener('click', function () {
    holat = holat === 'kamayish' ? 'osish' : holat === 'osish' ? 'kamayish' : 'osish';
    saralash.dataset.holat = holat;
    saralash.querySelector('span').textContent = holat === 'osish' ? "Soat: o'sish ↑" : 'Soat: kamayish ↓';
    chiz();
  });

  // Raqamlarni 0 dan sanash (~1.5 soniya)
  function sana(el) {
    var maqsad = +el.dataset.count;
    if (reduced) { el.textContent = maqsad; return; }
    var t0 = null, davom = 1500;
    el.textContent = '0';
    (function qadam(t) {
      if (t0 === null) t0 = t;
      var p = Math.min((t - t0) / davom, 1);
      el.textContent = Math.round(maqsad * (1 - Math.pow(1 - p, 3)));   // ease-out
      if (p < 1) requestAnimationFrame(qadam);
    })(performance.now());
  }
  var stat = document.querySelector('.plan-stats');
  var sonlar = stat.querySelectorAll('[data-count]');
  if ('IntersectionObserver' in window && !reduced) {
    var so = new IntersectionObserver(function (y) {
      if (y[0].isIntersecting) { so.disconnect(); sonlar.forEach(sana); }
    }, { threshold: 0.4 });
    so.observe(stat);
  }

  chiz();
})();
