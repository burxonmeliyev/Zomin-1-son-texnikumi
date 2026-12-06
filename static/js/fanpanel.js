/* Fan admin paneli (kutubxonasiz). openFan(id) — panelni ochadi. Ma'lumot serverda saqlanadi. */
(function () {
  'use strict';
  var root = document.getElementById('fanPanel');
  if (!root) return;
  var API = root.dataset.api;                       // /fan/0/panel/ — 0 o'rniga fan id qo'yiladi
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var fan = null, D = null, bolim = 'dastur', tab = 'javoblar', oldingiFokus = null;

  // ---------- Yordamchilar (matn faqat textContent orqali — XSS yo'q) ----------
  function h(tag, attrs, kids) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'class') e.className = attrs[k]; else if (k === 'text') e.textContent = attrs[k];
      else if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), attrs[k]); else e.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  function uid() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
  function csrf() { var m = document.cookie.match(/csrftoken=([^;]+)/); return m ? m[1] : ''; }
  function toast(t, bad) {
    var el = h('div', { class: 'fp-toast' + (bad ? ' fp-toast--bad' : ''), role: 'status', text: t });
    document.body.appendChild(el); setTimeout(function () { el.remove(); }, 2200);
  }

  // ---------- Namunaviy boshlang'ich ma'lumot (fan birinchi marta ochilganda) ----------
  function namuna() {
    var nat = [1, 2, 3, 4, 5].map(function (i) {
      return { id: 'n' + i, raqam: i, nom: i + '-natija', tavsif: "Natija tavsifini shu yerda tahrirlang." };
    });
    var ind = [], mav = [], k = 0;
    nat.forEach(function (n, i) {
      ind.push({ id: 'i' + i + 'a', natija: n.id, matn: n.raqam + '.1 indikator', ball: 5 });
      if (i % 2) ind.push({ id: 'i' + i + 'b', natija: n.id, matn: n.raqam + '.2 indikator', ball: 5 });
      for (var j = 1; j <= 3 + (i % 2); j++) mav.push({ id: 'm' + (++k), nom: n.raqam + '.' + j + '-mavzu', soat: 2, natija: n.id });
    });
    return {
      natijalar: nat, indikatorlar: ind, mavzular: mav,
      resurslar: [
        { id: 'r1', tur: 'pdf', nom: "O'quv qo'llanma", url: '' },
        { id: 'r2', tur: 'video', nom: 'Video dars', url: '' },
        { id: 'r3', tur: 'taqdimot', nom: 'Taqdimot', url: '' }],
      talabalar: ['Aliyev Jasur', 'Karimova Dilnoza', "Rahimov Sardor", 'Tosheva Madina', "Yo'ldoshev Akmal"].map(function (ism, i) {
        return { id: 't' + i, ism: ism, foiz: [86, 92, 64, 78, 55][i] };
      }),
      javoblar: [
        { id: 'j1', talaba: 'Aliyev Jasur', mavzu: '1.1-mavzu', holat: 'kutilmoqda', ball: null },
        { id: 'j2', talaba: 'Karimova Dilnoza', mavzu: '2.1-mavzu', holat: 'tekshirildi', ball: 5 },
        { id: 'j3', talaba: 'Rahimov Sardor', mavzu: '1.2-mavzu', holat: 'kutilmoqda', ball: null }],
      pasport: { bosqich: '1-kurs', tavsif: '' }
    };
  }

  // ---------- Saqlash ----------
  function saqla(xabar) {
    return fetch(API.replace('/0/', '/' + fan.id + '/'), {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf() }, body: JSON.stringify(D)
    }).then(function (r) { if (!r.ok) throw new Error(); toast(xabar || 'Saqlandi'); })
      .catch(function () { toast('Saqlanmadi — qayta urinib ko‘ring', true); });
  }

  // ---------- Modal (forma va tasdiq) ----------
  var modalOrqa = h('div', { class: 'fp-back', hidden: '' });
  document.body.appendChild(modalOrqa);
  var modalOldin = null;
  function modalYop() { modalOrqa.hidden = true; modalOrqa.textContent = ''; if (modalOldin) modalOldin.focus(); }
  function modalOch(sarlavha, tana, tugmalar) {
    modalOldin = document.activeElement;
    var m = h('div', { class: 'fp-modal', role: 'dialog', 'aria-modal': 'true', 'aria-label': sarlavha }, [h('h3', { text: sarlavha }), tana,
      h('div', { class: 'fp-modal-foot' }, tugmalar)]);
    modalOrqa.textContent = ''; modalOrqa.appendChild(m); modalOrqa.hidden = false;
    var f = m.querySelector('input,select,textarea,button'); if (f) f.focus();
  }
  modalOrqa.addEventListener('mousedown', function (e) { if (e.target === modalOrqa) modalYop(); });

  // Forma: maydonlar [{n, l, t:'text|number|textarea|select', opt:[[v,l]], req}]
  function forma(sarlavha, maydonlar, qiymat, saqlash) {
    var tana = h('form', { novalidate: '' }), inputs = {};
    maydonlar.forEach(function (m) {
      var el = m.t === 'textarea' ? h('textarea', { class: 'fp-in', rows: 3 })
        : m.t === 'select' ? h('select', { class: 'fp-in' }, m.opt.map(function (o) { return h('option', { value: o[0], text: o[1] }); }))
        : h('input', { class: 'fp-in', type: m.t || 'text' });
      el.value = qiymat[m.n] == null ? '' : qiymat[m.n];
      inputs[m.n] = el; tana.appendChild(h('label', {}, [m.l, el]));
    });
    function ok() {
      var v = {};
      for (var i = 0; i < maydonlar.length; i++) {
        var m = maydonlar[i], x = inputs[m.n].value.trim();
        if (m.req && !x) { inputs[m.n].focus(); toast('«' + m.l + '» to‘ldirilishi shart', true); return; }
        v[m.n] = m.t === 'number' ? (x === '' ? 0 : Number(x)) : x;
      }
      modalYop(); saqlash(v);
    }
    tana.addEventListener('submit', function (e) { e.preventDefault(); ok(); });
    modalOch(sarlavha, tana, [h('button', { class: 'fp-btn', type: 'button', text: 'Bekor qilish', onclick: modalYop }),
      h('button', { class: 'fp-btn fp-btn--grad', type: 'button', text: 'Saqlash', onclick: ok })]);
  }
  function tasdiq(matn, ha) {
    modalOch('Tasdiqlash', h('p', { text: matn }), [h('button', { class: 'fp-btn', type: 'button', text: 'Yo‘q', onclick: modalYop }),
      h('button', { class: 'fp-btn fp-btn--bad', type: 'button', text: 'Ha, o‘chirish', onclick: function () { modalYop(); ha(); } })]);
  }

  // ---------- Qo'shish / tahrirlash amallari ----------
  function natijaOpt() { return D.natijalar.map(function (n) { return [n.id, n.raqam + '-natija']; }); }
  function natijaNomi(id) { var n = D.natijalar.filter(function (x) { return x.id === id; })[0]; return n ? n.raqam + '-natija' : '—'; }
  function yangila(xabar) { chiz(); saqla(xabar); }

  function natijaForma(n) {
    forma(n ? 'Natijani tahrirlash' : 'O‘qitish natijasi qo‘shish', [
      { n: 'raqam', l: 'Natija raqami', t: 'number', req: true }, { n: 'nom', l: 'Nomi', req: true }, { n: 'tavsif', l: 'Tavsif', t: 'textarea' }],
      n || { raqam: D.natijalar.length + 1 }, function (v) {
        if (n) Object.assign(n, v); else { v.id = uid(); D.natijalar.push(v); }
        D.natijalar.sort(function (a, b) { return a.raqam - b.raqam; }); yangila();
      });
  }
  function indikatorForma(i) {
    if (!D.natijalar.length) { toast('Avval o‘qitish natijasi qo‘shing', true); return; }
    forma(i ? 'Indikatorni tahrirlash' : 'Baholash indikatori qo‘shish', [
      { n: 'natija', l: 'Qaysi natijaga tegishli', t: 'select', opt: natijaOpt() }, { n: 'matn', l: 'Indikator matni', t: 'textarea', req: true },
      { n: 'ball', l: 'Maksimal ball', t: 'number' }], i || { ball: 5, natija: D.natijalar[0].id }, function (v) {
        if (i) Object.assign(i, v); else { v.id = uid(); D.indikatorlar.push(v); } yangila();
      });
  }
  function mavzuForma(m) {
    forma(m ? 'Mavzuni tahrirlash' : 'Mavzu qo‘shish', [
      { n: 'nom', l: 'Mavzu nomi', req: true }, { n: 'soat', l: 'Soat', t: 'number' },
      { n: 'natija', l: 'Qaysi natijaga tegishli', t: 'select', opt: [['', '— bog‘lanmagan —']].concat(natijaOpt()) },
      { n: 'holat', l: 'Holati', t: 'select', opt: [['qoralama', 'Qoralama'], ['tayyor', 'Tayyor']] }],
      m || { soat: 2, natija: '', holat: 'qoralama' }, function (v) { if (m) Object.assign(m, v); else { v.id = uid(); D.mavzular.push(v); } yangila(); });
  }
  function resursForma(r) {
    forma(r ? 'Resursni tahrirlash' : 'Resurs qo‘shish', [
      { n: 'tur', l: 'Turi', t: 'select', opt: [['pdf', 'PDF'], ['video', 'Video'], ['taqdimot', 'Taqdimot'], ['havola', 'Havola']] },
      { n: 'nom', l: 'Nomi', req: true }, { n: 'url', l: 'Havola (https://...)' }], r || { tur: 'pdf' }, function (v) {
        if (v.url && !/^https?:\/\//i.test(v.url)) { toast('Havola http(s):// bilan boshlansin', true); return; }
        if (r) Object.assign(r, v); else { v.id = uid(); D.resurslar.push(v); } yangila();
      });
  }
  function ochir(royxat, obj, nom, keyin) {
    tasdiq('«' + nom + '» o‘chirilsinmi?', function () {
      D[royxat] = D[royxat].filter(function (x) { return x !== obj; }); if (keyin) keyin(); yangila('O‘chirildi');
    });
  }
  function amallar(tahrir, ochirish) {
    return h('div', { class: 'fp-actions' }, [
      h('button', { class: 'fp-btn fp-btn--sm', type: 'button', text: 'Tahrirlash', onclick: tahrir }),
      h('button', { class: 'fp-btn fp-btn--sm fp-btn--bad', type: 'button', text: 'O‘chirish', onclick: ochirish })]);
  }
  function bosh(t) { return h('p', { class: 'fp-empty', text: t }); }

  function tayyorFoiz() {
    var j = D.mavzular.length;
    return j ? Math.round(D.mavzular.filter(function (m) { return m.holat === 'tayyor'; }).length * 100 / j) : 0;
  }

  // ---------- Bo'limlar ----------
  var BOLIMLAR = [['dastur', 'Dastur'], ['pasport', 'Modul pasporti'], ['mavzular', 'Mavzular'], ['resurslar', 'Resurslar markazi'], ['talabalar', 'Talabalar']];

  function dastur() {
    var k = h('div', {}, [h('h2', { class: 'fp-h', text: 'Dastur tuzilmasi' })]);
    if (!D.natijalar.length) k.appendChild(bosh('Hali natija yo‘q. «Qo‘shish» → «O‘qitish natijasi».'));
    D.natijalar.forEach(function (n) {
      var ind = D.indikatorlar.filter(function (i) { return i.natija === n.id; });
      var mav = D.mavzular.filter(function (m) { return m.natija === n.id; });
      var ichki = h('div', { class: 'fp-sub' }, [
        n.tavsif ? h('span', { class: 'fp-muted', text: n.tavsif }) : null,
        h('b', { text: 'Baholash indikatorlari' }),
        ind.length ? null : h('span', { class: 'fp-muted', text: '—' })]);
      ind.forEach(function (i) {
        ichki.appendChild(h('div', { class: 'fp-row' }, [h('span', { text: i.matn + ' (maks. ' + i.ball + ' ball)' }),
          amallar(function () { indikatorForma(i); }, function () { ochir('indikatorlar', i, i.matn); })]));
      });
      ichki.appendChild(h('b', { text: 'Mavzular' }));
      if (!mav.length) ichki.appendChild(h('span', { class: 'fp-muted', text: '—' }));
      mav.forEach(function (m) { ichki.appendChild(h('span', { text: m.nom + ' · ' + m.soat + ' soat' })); });
      k.appendChild(h('details', { class: 'fp-card', open: '' }, [
        h('summary', {}, [h('b', { text: n.raqam + '-natija: ' + n.nom }),
          amallar(function () { natijaForma(n); }, function () {
            ochir('natijalar', n, n.nom, function () {
              D.indikatorlar = D.indikatorlar.filter(function (i) { return i.natija !== n.id; });
              D.mavzular.forEach(function (m) { if (m.natija === n.id) m.natija = ''; });
            });
          })]), ichki]));
    });
    return k;
  }

  function pasport() {
    var p = D.pasport = D.pasport || {};
    var bos = h('input', { class: 'fp-in', value: p.bosqich || '' }), tav = h('textarea', { class: 'fp-in', rows: 5 });
    tav.value = p.tavsif || '';
    return h('div', {}, [h('h2', { class: 'fp-h', text: 'Modul pasporti' }),
      h('div', { class: 'fp-card' }, [h('p', {}, [h('b', { text: 'Fan: ' }), fan.nom]), h('p', {}, [h('b', { text: 'Soat: ' }), String(fan.soat)]),
        h('p', { class: 'fp-muted', text: 'Fan nomi va soatini admin paneldagi «Fanlar» bo‘limida o‘zgartirasiz.' })]),
      h('label', { class: 'fp-muted' }, ['O‘qitish bosqichi', bos]), h('label', { class: 'fp-muted' }, ['Tavsif', tav]),
      h('button', { class: 'fp-btn fp-btn--grad', type: 'button', text: 'Saqlash', onclick: function () {
        p.bosqich = bos.value.trim(); p.tavsif = tav.value.trim(); saqla(); } })]);
  }

  var mQ = '', mS = '';
  function mavzular() {
    var q = h('input', { class: 'fp-in', type: 'search', placeholder: 'Mavzu qidirish...', 'aria-label': 'Mavzu qidirish', value: mQ });
    var s = h('select', { class: 'fp-in', 'aria-label': 'Tartiblash' }, [['', 'Tartib: kiritilgan'], ['nom', 'Nom bo‘yicha'], ['soat', 'Soat bo‘yicha']]
      .map(function (o) { return h('option', { value: o[0], text: o[1] }); }));
    s.value = mS;
    var ro = h('div');
    function tolla() {
      mQ = q.value; mS = s.value; ro.textContent = '';
      var l = D.mavzular.filter(function (m) { return m.nom.toLowerCase().indexOf(mQ.toLowerCase()) !== -1; });
      if (mS === 'nom') l.sort(function (a, b) { return a.nom.localeCompare(b.nom); });
      if (mS === 'soat') l.sort(function (a, b) { return b.soat - a.soat; });
      if (!l.length) ro.appendChild(bosh('Mavzu topilmadi.'));
      l.forEach(function (m) {
        ro.appendChild(h('div', { class: 'fp-card fp-row' }, [h('div', {}, [h('b', { text: m.nom }),
          h('div', { class: 'fp-muted', text: m.soat + ' soat · ' + natijaNomi(m.natija) + ' · ' + (m.holat === 'tayyor' ? 'tayyor' : 'qoralama') })]),
          amallar(function () { mavzuForma(m); }, function () { ochir('mavzular', m, m.nom); })]));
      });
    }
    q.addEventListener('input', tolla); s.addEventListener('change', tolla); tolla();
    return h('div', {}, [h('h2', { class: 'fp-h', text: 'Mavzular' }), h('div', { class: 'fp-tools' }, [q, s]), ro]);
  }

  var IKON = { pdf: 'bi-file-earmark-pdf', video: 'bi-play-btn', taqdimot: 'bi-easel', havola: 'bi-link-45deg' };
  function resurslar() {
    var g = h('div', { class: 'fp-grid' });
    if (!D.resurslar.length) g.appendChild(bosh('Resurs yo‘q.'));
    D.resurslar.forEach(function (r) {
      var a = /^https?:\/\//i.test(r.url || '') ? h('a', { href: r.url, target: '_blank', rel: 'noopener noreferrer', text: r.url }) : h('span', { class: 'fp-muted', text: r.url ? 'havola yaroqsiz' : 'havola kiritilmagan' });
      g.appendChild(h('div', { class: 'fp-card' }, [h('div', { class: 'fp-res' }, [h('i', { class: 'bi ' + (IKON[r.tur] || IKON.havola), 'aria-hidden': 'true' }),
        h('div', {}, [h('b', { text: r.nom }), h('div', {}, [a])])]), h('div', { style: 'margin-top:.6rem' }, [amallar(function () { resursForma(r); }, function () { ochir('resurslar', r, r.nom); })])]));
    });
    return h('div', {}, [h('div', { class: 'fp-row' }, [h('h2', { class: 'fp-h', text: 'Resurslar markazi' }),
      h('button', { class: 'fp-btn fp-btn--grad', type: 'button', text: '+ Resurs qo‘shish', onclick: function () { resursForma(); } })]), g]);
  }

  function talabalar() {
    var tabs = h('div', { class: 'fp-tabs', role: 'tablist' }, [['javoblar', 'Javoblarni tekshirish'], ['ozlashtirish', 'O‘zlashtirish']].map(function (t) {
      return h('button', { role: 'tab', type: 'button', 'aria-selected': String(tab === t[0]), text: t[1], onclick: function () { tab = t[0]; chiz(); } });
    }));
    var tana;
    if (tab === 'javoblar') {
      var tb = h('tbody');
      D.javoblar.forEach(function (j) {
        tb.appendChild(h('tr', {}, [h('td', { text: j.talaba }), h('td', { text: j.mavzu }),
          h('td', {}, [h('span', { class: 'fp-tag ' + (j.holat === 'tekshirildi' ? 'fp-tag--ok' : 'fp-tag--warn'), text: j.holat === 'tekshirildi' ? 'Tekshirildi' : 'Kutilmoqda' })]),
          h('td', { text: j.ball == null ? '—' : String(j.ball) }),
          h('td', {}, [h('button', { class: 'fp-btn fp-btn--sm', type: 'button', text: 'Tekshirish', onclick: function () {
            forma('Ball kiritish — ' + j.talaba, [{ n: 'ball', l: 'Ball', t: 'number', req: true }], { ball: j.ball == null ? '' : j.ball }, function (v) {
              j.ball = v.ball; j.holat = 'tekshirildi'; yangila(); });
          } })])]));
      });
      tana = D.javoblar.length ? h('div', { class: 'fp-scroll' }, [h('table', { class: 'fp-table' }, [h('thead', {}, [h('tr', {},
        ['Talaba', 'Mavzu', 'Holat', 'Ball', ''].map(function (x) { return h('th', { text: x }); }))]), tb])]) : bosh('Javob yo‘q.');
    } else {
      var jami = 0, g = h('div');
      D.talabalar.forEach(function (t) {
        jami += t.foiz;
        g.appendChild(h('div', { class: 'fp-card' }, [h('div', { class: 'fp-row' }, [h('b', { text: t.ism }), h('span', { text: t.foiz + '%' })]),
          h('div', { class: 'fp-bar', role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-valuenow': String(t.foiz), 'aria-label': t.ism + ' o‘zlashtirishi' },
            [h('span', { style: 'width:' + t.foiz + '%' })])]));
      });
      tana = h('div', {}, [h('div', { class: 'fp-card' }, [h('div', { class: 'fp-muted', text: 'Umumiy o‘rtacha' }),
        h('div', { class: 'fp-avg', text: (D.talabalar.length ? Math.round(jami / D.talabalar.length) : 0) + '%' })]), g,
        h('p', { class: 'fp-muted', text: 'Talabalar ro‘yxati — namuna ma‘lumot.' })]);
    }
    return h('div', {}, [h('h2', { class: 'fp-h', text: 'Talabalar' }), tabs, tana]);
  }

  // ---------- Asosiy chizish ----------
  var main = null;
  function chiz() {
    root.textContent = '';
    var menu = h('div', { class: 'fp-menu', hidden: '', role: 'menu' }, [
      ['O‘qitish natijasi', function () { natijaForma(); }], ['Baholash indikatori', function () { indikatorForma(); }], ['Mavzu', function () { mavzuForma(); }]
    ].map(function (x) { return h('button', { type: 'button', role: 'menuitem', text: x[0], onclick: function () { menu.hidden = true; x[1](); } }); }));
    var qosh = h('button', { class: 'fp-btn fp-btn--grad', type: 'button', 'aria-haspopup': 'true', text: '+ Qo‘shish', onclick: function () { menu.hidden = !menu.hidden; } });
    var nav = h('nav', { class: 'fp-nav', 'aria-label': 'Fan bo‘limlari' }, BOLIMLAR.map(function (b) {
      return h('button', { type: 'button', text: b[1], 'aria-current': String(bolim === b[0]), onclick: function () { bolim = b[0]; chiz(); } });
    }));
    var kontent = { dastur: dastur, pasport: pasport, mavzular: mavzular, resurslar: resurslar, talabalar: talabalar }[bolim]();
    main = h('main', { class: 'fp-main' }, [kontent]);
    root.appendChild(h('div', { class: 'fp-wrap' }, [
      h('div', { class: 'fp-top' }, [
        h('div', {}, [h('button', { class: 'fp-btn fp-btn--sm', type: 'button', text: '← Fanlarga qaytish', onclick: yop }),
          h('h1', { class: 'fp-title' }, [String(fan.tartib).padStart(2, '0') + ' · ' + fan.nom + ' ', h('small', { text: '· ' + fan.soat + ' soat · tayyorlik ' + tayyorFoiz() + '%' })])]),
        h('div', { class: 'fp-top-right' }, [qosh, menu])]),
      h('div', { class: 'fp-body' }, [nav, main])]));
  }

  function ochish(id) {
    oldingiFokus = document.activeElement;
    fetch(API.replace('/0/', '/' + id + '/'), { credentials: 'same-origin' }).then(function (r) { if (!r.ok) throw new Error(); return r.json(); })
      .then(function (j) {
        // To'liq modulli fan (Kompyuter tizimlari) — haqiqiy o'qituvchi paneli
        if (j.modul && root.dataset.modulUrl) { window.location.href = root.dataset.modulUrl; return; }
        fan = j; D = j.panel && j.panel.natijalar ? j.panel : namuna();
        ['natijalar', 'indikatorlar', 'mavzular', 'resurslar', 'talabalar', 'javoblar'].forEach(function (k) { D[k] = D[k] || []; });
        bolim = 'dastur'; tab = 'javoblar'; mQ = mS = '';
        chiz(); root.hidden = false; root.scrollTop = 0; document.body.classList.add('fp-ochiq');
        if (!j.panel || !j.panel.natijalar) saqla('Namunaviy ma‘lumot yaratildi');
      }).catch(function () { toast('Panelni ochib bo‘lmadi', true); });
  }
  function yop() { root.hidden = true; document.body.classList.remove('fp-ochiq'); if (oldingiFokus) oldingiFokus.focus(); }

  // Esc: avval modal, keyin panel. Tab: fokus modal ichida qoladi.
  document.addEventListener('keydown', function (e) {
    if (!modalOrqa.hidden) {
      if (e.key === 'Escape') { e.stopPropagation(); modalYop(); }
      if (e.key === 'Tab') {
        var el = modalOrqa.querySelectorAll('input,select,textarea,button'); if (!el.length) return;
        var a = el[0], z = el[el.length - 1];
        if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
        else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
      }
    } else if (e.key === 'Escape' && !root.hidden) yop();
  }, true);

  window.openFan = ochish;       // fanlar sahifasidan: openFan(id)
})();
