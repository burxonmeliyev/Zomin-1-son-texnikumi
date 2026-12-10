/* O'quv rejasi: kartalar massivdan yaratiladi (kutubxonasiz) */
(function () {
  'use strict';

  // Ma'lumot — admin panelda kiritilgan fanlar (sahifaga json sifatida beriladi)
  var xom = document.getElementById('planGrid');
  var fanlar = JSON.parse((xom && xom.dataset.fanlar) || '[]').map(function (f, i) {
    return { id: f.id, slug: f.slug, url: f.url, n: i + 1, nom: f.nom, soat: f.soat, modul: f.modul, tafsilot: f.bor, mavzu: f.mavzu || 0, natija: f.natija || 0, tayyor: f.tayyor || 0 };
  });
  var ASOSIY_CHEGARA = 150;   // shundan ko'p soatli fanlar "asosiy" hisoblanadi

  var grid = document.getElementById('planGrid');
  if (!grid) return;
  var qidiruv = document.getElementById('planQidiruv');
  var saralash = document.getElementById('planSaralash');
  var bosh = document.getElementById('planBosh');
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var jami = fanlar.reduce(function (a, f) { return a + f.soat; }, 0);
  var eng = Math.max.apply(null, fanlar.map(function (f) { return f.soat; }).concat([1]));
  var holat = '';
  var filtr = '';   // '' | 'asosiy' | 'qisqa'   // '' | 'osish' | 'kamayish'

  document.getElementById('planSub').textContent = fanlar.length + ' ta fan · jami ' + jami + ' soat';
  document.getElementById('statSoat').dataset.count = jami;
  document.getElementById('statFan').dataset.count = fanlar.length;

  function pad(n) { return n < 10 ? '0' + n : String(n); }

  // Fanga mos oddiy inline SVG ikonkalar (nom bo'yicha tanlanadi)
  var S = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">';
  var IKON = {
    qalqon: S + '<path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/></svg>',
    kompyuter: S + '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>',
    chip: S + '<rect x="7" y="7" width="10" height="10" rx="1.5"/><path d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4"/></svg>',
    media: S + '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9.5v5l4.5-2.5z"/></svg>',
    elektr: S + '<path d="M13 2L5 14h6l-1 8 8-12h-6z"/></svg>',
    kod: S + '<path d="M8 8l-5 4 5 4M16 8l5 4-5 4M14 5l-4 14"/></svg>',
    qulf: S + '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/></svg>',
    server: S + '<rect x="3" y="4" width="18" height="6" rx="1.5"/><rect x="3" y="14" width="18" height="6" rx="1.5"/><path d="M7 7h.01M7 17h.01"/></svg>'
  };
  function ikon(nom) {
    var n = nom.toLowerCase();
    if (/mehnat|xavfsizlik texnika|muhofaza/.test(n)) return IKON.qalqon;
    if (/axborot xavfsizligi/.test(n)) return IKON.qulf;
    if (/media/.test(n)) return IKON.media;
    if (/elektr/.test(n)) return IKON.elektr;
    if (/dastur/.test(n)) return IKON.kod;
    if (/apparat|chip|servis/.test(n)) return IKON.chip;
    if (/operatsion|server/.test(n)) return IKON.server;
    return IKON.kompyuter;
  }
  var adminPanel = !!document.getElementById('fanPanel');   // faqat ruxsati bor adminga

  // Bitta karta yaratish
  function karta(f) {
    var foiz = Math.round(f.soat / eng * 100);          // eng katta soat = 100%
    var a = document.createElement('article');
    a.className = 'plan-card' + (f.soat > ASOSIY_CHEGARA ? ' plan-card--asosiy' : '');
    a.setAttribute('role', 'listitem');
    a.tabIndex = 0;
    a.dataset.n = f.n;
    a.dataset.id = f.id;
    a.title = f.tafsilot ? 'Batafsil ochish' : '';
    a.innerHTML =
      (f.soat > ASOSIY_CHEGARA ? '<span class="plan-badge">Asosiy fan</span>' : '') +
      '<span class="plan-raqam" aria-hidden="true">' + pad(f.n) + '</span>' +
      '<span class="plan-ikon">' + ikon(f.nom) + '</span>' +
      '<h3 class="plan-nom"></h3>' +
      '<p class="plan-soat"><b>' + f.soat + '</b> soat</p>' +
      '<p class="plan-stat-qator"><span><i class="bi bi-journal-text" aria-hidden="true"></i> <b>' + f.mavzu + '</b> mavzu</span>' +
      '<span><i class="bi bi-bullseye" aria-hidden="true"></i> <b>' + f.natija + '</b> natija</span></p>' +
      '<div class="plan-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + foiz + '"' +
      ' aria-label="' + f.soat + ' soat, eng katta fanga nisbatan ' + foiz + '%">' +
      '<span class="plan-bar-fill" data-w="' + foiz + '"></span></div>';
    a.querySelector('.plan-nom').textContent = f.nom;     // xavfsiz matn
    if (adminPanel) {
      var g = document.createElement('button');
      g.type = 'button'; g.className = 'plan-sozlama'; g.setAttribute('aria-label', 'Fan admin paneli: ' + f.nom);
      g.innerHTML = '<i class="bi bi-gear" aria-hidden="true"></i>';
      g.addEventListener('click', function (e) { e.stopPropagation(); if (window.openFan) window.openFan(f.id); });
      g.addEventListener('keydown', function (e) { e.stopPropagation(); });
      a.appendChild(g);
    }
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

  // Topilgan matnni <mark> bilan belgilash (faqat textContent / createElement — xavfsiz)
  function belgila(el, matn, q) {
    el.textContent = '';
    var i = q ? matn.toLowerCase().indexOf(q) : -1;
    if (i < 0) { el.textContent = matn; return; }
    el.appendChild(document.createTextNode(matn.slice(0, i)));
    var m = document.createElement('mark'); m.textContent = matn.slice(i, i + q.length); el.appendChild(m);
    el.appendChild(document.createTextNode(matn.slice(i + q.length)));
  }

  // Ro'yxatni qidiruv va saralashga qarab qayta chizish (FLIP: kartalar silliq o'rin almashadi)
  var kesh = {};
  function chiz() {
    var q = qidiruv.value.trim().toLowerCase();
    var royxat = fanlar.filter(function (f) {
      if (filtr === 'asosiy' && f.soat <= ASOSIY_CHEGARA) return false;
      if (filtr === 'qisqa' && f.soat > 70) return false;
      return f.nom.toLowerCase().indexOf(q) !== -1;
    });
    if (holat === 'osish') royxat.sort(function (a, b) { return a.soat - b.soat || a.n - b.n; });
    if (holat === 'kamayish') royxat.sort(function (a, b) { return b.soat - a.soat || a.n - b.n; });

    // F — avvalgi o'rinlar
    var eski = {};
    Array.prototype.forEach.call(grid.children, function (el) { eski[el.dataset.id] = el.getBoundingClientRect(); });

    grid.textContent = '';
    bosh.hidden = royxat.length > 0 || !fanlar.length;
    royxat.forEach(function (f, i) {
      var el = kesh[f.id] || (kesh[f.id] = karta(f));
      el._tartib = i % 3;
      belgila(el.querySelector('.plan-nom'), f.nom, q);
      grid.appendChild(el);
      if (!el.classList.contains('korindi')) {
        if (kuzatuvchi && !reduced) kuzatuvchi.observe(el);
        else { el.classList.add('korindi'); el.querySelector('.plan-bar-fill').style.width = (f.soat / eng * 100) + '%'; }
      }
    });

    // L, I, P — yangi o'rinlardan eskisiga qaytib, transform bilan joyiga siljish
    if (reduced || !grid.animate) return;
    royxat.forEach(function (f) {
      var el = kesh[f.id];
      if (!el.classList.contains('korindi')) return;
      var r0 = eski[f.id], r1 = el.getBoundingClientRect();
      if (r0) {
        var dx = r0.left - r1.left, dy = r0.top - r1.top;
        if (dx || dy) el.animate([{ transform: 'translate(' + dx + 'px,' + dy + 'px)' }, { transform: 'none' }], { duration: 450, easing: 'cubic-bezier(.22,.8,.3,1)' });
      } else {
        el.animate([{ opacity: 0, transform: 'translateY(20px) scale(.96)' }, { opacity: 1, transform: 'none' }], { duration: 400, easing: 'ease-out' });
      }
    });
  }

  // Kursor atrofida yorug'lik dog'i
  grid.addEventListener('mousemove', function (e) {
    var k = e.target.closest('.plan-card'); if (!k) return;
    var r = k.getBoundingClientRect();
    k.style.setProperty('--mx', (e.clientX - r.left) + 'px');
    k.style.setProperty('--my', (e.clientY - r.top) + 'px');
    // 3D tilt: kursorga qarab biroz egilish
    if (!reduced) {
      k.style.setProperty('--rx', (((e.clientY - r.top) / r.height - .5) * -7).toFixed(2) + 'deg');
      k.style.setProperty('--ry', (((e.clientX - r.left) / r.width - .5) * 9).toFixed(2) + 'deg');
    }
  });
  grid.addEventListener('mouseout', function (e) {
    var k = e.target.closest('.plan-card');
    if (k && !k.contains(e.relatedTarget)) { k.style.setProperty('--rx', '0deg'); k.style.setProperty('--ry', '0deg'); }
  });

  // Fan bosilganda batafsil qism ochiladi (hozircha faqat tafsiloti bor fanlar uchun)
  var panel = document.getElementById('fanTafsilot');
  // Oyna va admin paneli <body> ning to'g'ridan-to'g'ri farzandi bo'ladi: ota-elementdagi transform/filter
  // (masalan sahifa animatsiyasi) position:fixed ni buzmasin va scroll doim ishlasin.
  [panel, document.getElementById('fanPanel')].forEach(function (el) {
    if (el && el.parentNode !== document.body) document.body.appendChild(el);
  });
  var eslatma = document.getElementById('planEslatma');
  var oldingi = null;   // yopilganda fokus qaytariladigan element
  var ochiqFan = null;   // hozir ochiq fan (brauzer tarixi uchun)

  // Fan paneli BARCHA fanlar uchun bir xil: /fan/<slug>/?oyna=1 dan yuklanadi (bir marta, keyin xotiradan)
  var ichki = document.getElementById('fanIchki');
  var keshHtml = {};
  var soralgan = null;   // eskirgan javob oynani buzmasligi uchun
  function xatoHolati(f) {
    ichki.textContent = '';
    var p = document.createElement('p'); p.className = 'empty-note';
    p.textContent = 'Fan ma’lumotlarini yuklab bo‘lmadi. ';
    var a = document.createElement('a'); a.href = f.url || '#'; a.textContent = 'Alohida sahifada ochish';
    p.appendChild(a); ichki.appendChild(p); ichki.setAttribute('aria-busy', 'false');
  }
  function yukla(f) {
    if (!ichki) return;
    soralgan = f.id;
    if (keshHtml[f.id]) { ichki.innerHTML = keshHtml[f.id]; ichki.setAttribute('aria-busy', 'false'); return; }
    ichki.setAttribute('aria-busy', 'true');
    ichki.innerHTML = '<div class="fan-yuklanmoqda" role="status"><span class="spinner-border spinner-border-sm" aria-hidden="true"></span> Yuklanmoqda…</div>';
    fetch(f.url + '?oyna=1', { credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (html) {
        keshHtml[f.id] = html;
        if (soralgan === f.id && !panel.hidden) { ichki.innerHTML = html; ichki.setAttribute('aria-busy', 'false'); panel.scrollTop = 0; }
      })
      .catch(function () { if (soralgan === f.id) xatoHolati(f); });
  }
  function ochish(n, tarixsiz) {
    var f = fanlar.filter(function (x) { return x.n === n; })[0];
    if (!f || !panel) return;
    eslatma.hidden = true;
    document.getElementById('fanTafsilotNom').textContent = f.nom;
    // Tayyorlik barcha fanlarga nisbatan; ostida tanlangan fanning o'z holati
    var tayyorFan = function (x) { return x.mavzu > 0 && x.tayyor >= x.mavzu; };
    var jamiFan = fanlar.length, tayyorSoni = fanlar.filter(tayyorFan).length;
    var foiz = jamiFan ? Math.round(tayyorSoni * 100 / jamiFan) : 0;
    var jamiSoat = fanlar.reduce(function (a, x) { return a + x.soat; }, 0);
    document.getElementById('fanTayyorFoiz').textContent = foiz + '%';
    document.getElementById('fanTayyorSon').textContent = jamiFan + ' ta fandan ' + tayyorSoni + ' tasi tayyor';
    var tb = document.getElementById('fanTayyorBar');
    tb.setAttribute('aria-valuenow', foiz); tb.firstElementChild.style.width = foiz + '%';
    document.getElementById('fanTayyorFan').textContent = '«' + f.nom + '»: ' +
      (f.mavzu ? f.mavzu + ' ta mavzudan ' + f.tayyor + ' tasi tayyor' : 'mavzular hali kiritilmagan') +
      ' · ' + (tayyorFan(f) ? 'tayyor' : 'qoralama') +
      ' · umumiy hajmning ' + (jamiSoat ? Math.round(f.soat * 100 / jamiSoat) : 0) + '% (' + f.soat + ' / ' + jamiSoat + ' soat)';
    yukla(f);
    var tolaSahifa = document.getElementById('fanTolaSahifa');
    if (tolaSahifa && f.url) tolaSahifa.href = f.url;
    if (!ochiqFan) oldingi = document.activeElement;
    panel.hidden = false;
    panel.scrollTop = 0;
    document.body.classList.add('fan-ochiq');
    document.getElementById('fanYopish').focus();
    // «Orqaga» tugmasi oynani yopsin: ochilganda tarixga yozuv qo'shiladi
    if (!tarixsiz && !ochiqFan && f.slug && window.history && history.pushState) {
      history.pushState({ fan: f.slug }, '', '#fan-' + f.slug);
    }
    ochiqFan = f.slug || String(f.id);
  }
  // Yopish: overflow DOIM tiklanadi
  function yopish(tarixsiz) {
    var och = !panel.hidden;
    panel.hidden = true;
    document.body.classList.remove('fan-ochiq');
    document.body.style.removeProperty('overflow');
    var edi = ochiqFan; ochiqFan = null;
    if (och && oldingi && oldingi.focus) oldingi.focus();
    if (och && !tarixsiz && edi && history.state && history.state.fan && history.back) history.back();
  }
  window.addEventListener('popstate', function () {
    var m = /^#fan-(.+)$/.exec(location.hash);
    if (m) { var f = fanlar.filter(function (x) { return x.slug === m[1]; })[0]; if (f) { ochish(f.n, true); return; } }
    if (!panel.hidden) yopish(true);
  });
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
  qidiruv.addEventListener('keydown', function (e) { if (e.key === 'Escape' && qidiruv.value) { qidiruv.value = ''; chiz(); e.stopPropagation(); } });
  document.querySelectorAll('.plan-chip').forEach(function (c) {
    c.addEventListener('click', function () {
      filtr = c.dataset.filtr;
      document.querySelectorAll('.plan-chip').forEach(function (x) { var on = x === c; x.classList.toggle('is-on', on); x.setAttribute('aria-pressed', String(on)); });
      chiz();
    });
  });
  saralash.addEventListener('click', function () {
    holat = holat === 'kamayish' ? 'osish' : holat === 'osish' ? 'kamayish' : 'osish';
    saralash.dataset.holat = holat;
    document.getElementById('planSaralashMatn').textContent = holat === 'osish' ? "Soat: o'sish" : 'Soat: kamayish';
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
  } else {
    sonlar.forEach(sana);   // animatsiyasiz: sonlar darhol yoziladi (aks holda 0 bo'lib qoladi)
  }

  chiz();
  (function () {
    var m = /^#fan-(.+)$/.exec(location.hash);
    var f = m && fanlar.filter(function (x) { return x.slug === m[1]; })[0];
    if (f) ochish(f.n, true);
  })();
})();
