/* Bosh sahifa qo'shimcha interaktivligi (kutubxonasiz): ripple, magnit, nusxalash, tooltip */
(function () {
  'use strict';
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Ripple (to'lqin) va magnit effekt — tugmalarda
  var tugmalar = '.btn-rtr, .btn-rtr-outline, .plan-sort, .plan-chip';
  document.addEventListener('click', function (e) {
    var b = e.target.closest(tugmalar);
    if (!b || reduced) return;
    var r = b.getBoundingClientRect(), d = Math.max(r.width, r.height) * 2;
    var t = document.createElement('span');
    t.className = 'ripple';
    t.style.cssText = 'width:' + d + 'px;height:' + d + 'px;left:' + (e.clientX - r.left - d / 2) + 'px;top:' + (e.clientY - r.top - d / 2) + 'px';
    b.appendChild(t);
    setTimeout(function () { t.remove(); }, 650);
  });
  if (!reduced && window.matchMedia('(hover: hover)').matches) {
    document.addEventListener('mousemove', function (e) {
      var b = e.target.closest && e.target.closest('.btn-rtr-lg, .plan-sort');
      if (!b) return;
      var r = b.getBoundingClientRect();
      b.style.transform = 'translate(' + ((e.clientX - r.left - r.width / 2) * .12).toFixed(1) + 'px,' + ((e.clientY - r.top - r.height / 2) * .2).toFixed(1) + 'px)';
    });
    document.addEventListener('mouseout', function (e) {
      var b = e.target.closest && e.target.closest('.btn-rtr-lg, .plan-sort');
      if (b && !b.contains(e.relatedTarget)) b.style.transform = '';
    });
  }

  // Footerdagi telefon va email'ni bosganda nusxalash
  function toast(t) {
    var el = document.createElement('div');
    el.className = 'nusxa-toast'; el.setAttribute('role', 'status'); el.textContent = t;
    document.body.appendChild(el);
    setTimeout(function () { el.remove(); }, 1800);
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest('[data-nusxa]');
    if (!a) return;
    e.preventDefault();
    var v = a.getAttribute('data-nusxa');
    var ok = function () { toast('Nusxalandi: ' + v); };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(v).then(ok, function () { window.location.href = a.href; });
    else {                                           // http:// da zaxira usul
      var ta = document.createElement('textarea'); ta.value = v; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy') ? ok() : (window.location.href = a.href); } catch (x) { window.location.href = a.href; }
      ta.remove();
    }
  });

  // Doira progress tooltip
  var ring = document.querySelector('.course-status');
  var sub = document.querySelector('.status-sub');
  if (ring && sub) ring.setAttribute('title', sub.textContent.trim());
})();
