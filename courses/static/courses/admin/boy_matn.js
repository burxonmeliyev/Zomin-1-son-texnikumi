/* ==========================================================================
   Admin panel: oddiy rich text muharrir (tashqi kutubxonasiz, oflayn)
   textarea.boy-matn -> asboblar paneli + contenteditable maydon
   ========================================================================== */
(function () {
  'use strict';

  var RUXSAT_TEGLAR = [
    'P', 'BR', 'B', 'STRONG', 'I', 'EM', 'U', 'S', 'SUB', 'SUP',
    'H2', 'H3', 'H4', 'UL', 'OL', 'LI', 'A', 'BLOCKQUOTE', 'CODE', 'PRE',
    'TABLE', 'THEAD', 'TBODY', 'TR', 'TH', 'TD', 'HR', 'IMG'
  ];
  var ATTR = { A: ['href', 'target'], IMG: ['src', 'alt'], TD: ['colspan', 'rowspan'], TH: ['colspan', 'rowspan'] };
  var OCHIRILADIGAN = ['SCRIPT', 'STYLE', 'META', 'LINK', 'TITLE', 'XML', 'O:P', 'IFRAME', 'OBJECT'];

  var TUGMALAR = [
    { cmd: 'bold', label: '<b>B</b>', title: 'Qalin (Ctrl+B)' },
    { cmd: 'italic', label: '<i>I</i>', title: 'Kursiv (Ctrl+I)' },
    { cmd: 'underline', label: '<u>U</u>', title: 'Tagiga chizilgan (Ctrl+U)' },
    { sep: true },
    { cmd: 'formatBlock', arg: 'H2', label: 'H2', title: 'Sarlavha' },
    { cmd: 'formatBlock', arg: 'H3', label: 'H3', title: 'Kichik sarlavha' },
    { cmd: 'formatBlock', arg: 'P', label: '¶', title: 'Oddiy matn' },
    { cmd: 'formatBlock', arg: 'BLOCKQUOTE', label: '❝', title: 'Iqtibos / muhim eslatma' },
    { sep: true },
    { cmd: 'insertUnorderedList', label: '• ro\'yxat', title: 'Belgili ro\'yxat' },
    { cmd: 'insertOrderedList', label: '1. ro\'yxat', title: 'Raqamli ro\'yxat' },
    { sep: true },
    { cmd: 'createLink', label: '🔗', title: 'Havola qo\'shish' },
    { cmd: 'unlink', label: '⛓̸', title: 'Havolani olib tashlash' },
    { cmd: 'insertTable', label: '▦', title: 'Jadval qo\'shish' },
    { sep: true },
    { cmd: 'removeFormat', label: '✕ format', title: 'Formatlashni tozalash' },
    { cmd: 'undo', label: '↶', title: 'Bekor qilish (Ctrl+Z)' },
    { cmd: 'redo', label: '↷', title: 'Qaytarish (Ctrl+Y)' },
    { sep: true },
    { cmd: 'source', label: '&lt;/&gt; HTML', title: 'HTML kodini ko\'rish / tahrirlash' }
  ];

  /* Word va saytlardan nusxalangan matnni tozalash */
  function tozalash(html) {
    var tpl = document.createElement('template');
    tpl.innerHTML = html
      .replace(/<!--[\s\S]*?-->/g, '')
      .replace(/<\/?o:p[^>]*>/gi, '');

    function yur(node) {
      Array.prototype.slice.call(node.childNodes).forEach(function (el) {
        if (el.nodeType === 8) { el.remove(); return; }
        if (el.nodeType !== 1) return;
        var tag = el.tagName.toUpperCase();
        if (OCHIRILADIGAN.indexOf(tag) !== -1) { el.remove(); return; }
        yur(el);
        if (tag === 'H1') {               // H1 sahifa sarlavhasi uchun band
          var h2 = document.createElement('h2');
          while (el.firstChild) h2.appendChild(el.firstChild);
          el.replaceWith(h2);
          return;
        }
        if (RUXSAT_TEGLAR.indexOf(tag) === -1) {   // span, font, div ... -> ochib yuborish
          var frag = document.createDocumentFragment();
          while (el.firstChild) frag.appendChild(el.firstChild);
          if (tag === 'DIV') frag.appendChild(document.createElement('br'));
          el.replaceWith(frag);
          return;
        }
        var ruxsat = ATTR[tag] || [];
        Array.prototype.slice.call(el.attributes).forEach(function (a) {
          if (ruxsat.indexOf(a.name.toLowerCase()) === -1) el.removeAttribute(a.name);
        });
        if (tag === 'A') {
          var href = el.getAttribute('href') || '';
          if (/^\s*javascript:/i.test(href)) el.removeAttribute('href');
        }
      });
    }
    yur(tpl.content);
    var div = document.createElement('div');
    div.appendChild(tpl.content);
    return div.innerHTML;
  }

  function jadvalHtml(qator, ustun) {
    var h = '<table><tbody>';
    for (var i = 0; i < qator; i++) {
      h += '<tr>';
      for (var j = 0; j < ustun; j++) h += (i === 0 ? '<th>&nbsp;</th>' : '<td>&nbsp;</td>');
      h += '</tr>';
    }
    return h + '</tbody></table><p><br></p>';
  }

  function ornatish(textarea) {
    if (textarea.dataset.bmReady) return;
    textarea.dataset.bmReady = '1';

    var wrap = document.createElement('div');
    wrap.className = 'bm-wrap';
    var toolbar = document.createElement('div');
    toolbar.className = 'bm-toolbar';
    toolbar.setAttribute('role', 'toolbar');
    var editor = document.createElement('div');
    editor.className = 'bm-editor';
    editor.contentEditable = 'true';
    editor.setAttribute('data-placeholder', 'Mavzu bayonini shu yerga yozing yoki Word\'dan nusxalab qo\'ying...');
    editor.innerHTML = textarea.value;

    textarea.parentNode.insertBefore(wrap, textarea);
    wrap.appendChild(toolbar);
    wrap.appendChild(editor);
    wrap.appendChild(textarea);

    var hint = document.createElement('p');
    hint.className = 'bm-hint';
    hint.textContent = "Word'dan nusxalangan matn avtomatik tozalanadi (shrift va ranglar olib tashlanadi, tuzilma saqlanadi).";
    wrap.parentNode.insertBefore(hint, wrap.nextSibling);

    function sinx() { textarea.value = editor.innerHTML.trim() === '<br>' ? '' : editor.innerHTML; }

    TUGMALAR.forEach(function (t) {
      if (t.sep) {
        var s = document.createElement('span');
        s.className = 'bm-sep';
        toolbar.appendChild(s);
        return;
      }
      var b = document.createElement('button');
      b.type = 'button';
      b.innerHTML = t.label;
      b.title = t.title;
      b.setAttribute('aria-label', t.title);
      b.addEventListener('mousedown', function (e) { e.preventDefault(); });  // fokus yo'qolmasin
      b.addEventListener('click', function () {
        if (t.cmd === 'source') {
          if (wrap.classList.contains('is-source')) {
            editor.innerHTML = tozalash(textarea.value);
            wrap.classList.remove('is-source');
            b.classList.remove('is-active');
          } else {
            sinx();
            wrap.classList.add('is-source');
            b.classList.add('is-active');
          }
          return;
        }
        if (wrap.classList.contains('is-source')) return;
        editor.focus();
        if (t.cmd === 'createLink') {
          var url = window.prompt('Havola manzili (https://...)', 'https://');
          if (url && url !== 'https://') document.execCommand('createLink', false, url);
        } else if (t.cmd === 'insertTable') {
          var o = window.prompt("Jadval o'lchami: qatorlar x ustunlar", '3x3');
          var m = o && o.match(/(\d+)\s*[x×*]\s*(\d+)/i);
          if (m) document.execCommand('insertHTML', false, jadvalHtml(Math.min(+m[1], 30), Math.min(+m[2], 10)));
        } else if (t.cmd === 'formatBlock') {
          document.execCommand('formatBlock', false, '<' + t.arg + '>');
        } else {
          document.execCommand(t.cmd, false, null);
        }
        sinx();
      });
      toolbar.appendChild(b);
    });

    editor.addEventListener('input', sinx);
    editor.addEventListener('blur', sinx);
    editor.addEventListener('paste', function (e) {
      var cd = e.clipboardData || window.clipboardData;
      if (!cd) return;
      e.preventDefault();
      var html = cd.getData('text/html');
      if (html) {
        document.execCommand('insertHTML', false, tozalash(html));
      } else {
        var text = cd.getData('text/plain') || '';
        var safe = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
        var paragraflar = safe.split(/\r?\n\s*\r?\n/).map(function (p) {
          return '<p>' + p.replace(/\r?\n/g, '<br>') + '</p>';
        });
        document.execCommand('insertHTML', false, paragraflar.join(''));
      }
      sinx();
    });

    var form = textarea.form;
    if (form) {
      form.addEventListener('submit', function () {
        if (wrap.classList.contains('is-source')) {
          textarea.value = tozalash(textarea.value);
        } else {
          sinx();
        }
      });
    }
  }

  function boshlash() {
    try { document.execCommand('defaultParagraphSeparator', false, 'p'); } catch (e) {}
    document.querySelectorAll('textarea.boy-matn:not([data-boy-tayyor])').forEach(function (t) {
      t.setAttribute('data-boy-tayyor', '');
      ornatish(t);
    });
  }
  // Oddiy yuklanishda ham, panel ichida yonma-yon ochilganda ham ishlaydi
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boshlash);
  else boshlash();
})();
