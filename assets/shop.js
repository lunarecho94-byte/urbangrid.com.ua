/* URBAN — картки товарів для каталогу і блоку «Дивіться також» */
/* Сайт має одну (світлу) тему оформлення в стилі URBAN */
try { document.documentElement.classList.remove('dark'); localStorage.setItem('theme', 'light'); } catch (e) {}
(function () {
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = (n) => Number(n).toLocaleString('uk-UA').replace(/ /g, ' ');

  function productCard(p) {
    const discount = p.oldPrice && p.oldPrice > p.price ? Math.round((1 - p.price / p.oldPrice) * 100) : 0;
    const tags = [p.isNew ? '<span class="u-tag u-tag-new">Новинка</span>' : '', p.badge && !(p.isNew && /Новинка/.test(p.badge)) ? `<span class="u-tag u-tag-cat">${esc(String(p.badge).replace(/^[^\p{L}\p{N}]+/u, ''))}</span>` : '', discount ? `<span class="u-tag u-tag-sale">-${discount}%</span>` : ''].join('');
    const fav = window.UrbanFav && window.UrbanFav.has(p.slug);
    // Картка (етап 3): фото — посилання, сердечко «Обране» і «Швидкий перегляд» — окремі кнопки (не всередині посилання)
    return `
      <div class="u-card group" data-slug="${esc(p.slug)}">
        <span class="u-card-img">
          <a href="${esc(p.url)}" class="u-card-hit" tabindex="-1" aria-hidden="true">
            <img src="${esc(p.image)}" alt="${esc(p.name)}" width="600" height="600" loading="lazy" class="u-card-img1">
            ${p.image2 ? `<img src="${esc(p.image2)}" alt="" width="600" height="600" loading="lazy" class="u-card-img2">` : ''}
          </a>
          ${tags ? `<span class="u-tags">${tags}</span>` : ''}
          <button type="button" class="u-fav js-fav${fav ? ' is-on' : ''}" data-fav="${esc(p.slug)}" aria-pressed="${fav ? 'true' : 'false'}" aria-label="${fav ? 'Прибрати з обраного' : 'Додати в обране'}"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 21s-7.5-4.6-9.6-9.2C.9 8.4 3 4.5 6.8 4.5c2.1 0 3.6 1.1 5.2 3 1.6-1.9 3.1-3 5.2-3 3.8 0 5.9 3.9 4.4 7.3C19.5 16.4 12 21 12 21z"/></svg></button>
          <button type="button" class="u-qv-btn js-qv" data-qv="${esc(p.slug)}">Швидкий перегляд</button>
        </span>
        <a href="${esc(p.url)}" class="u-card-body">
          ${p.brand ? `<span class="u-card-brand">${esc(p.brandName)}${p.origin === 'original' ? ' · оригінал' : ''}</span>` : ''}
          <span class="u-card-name">${esc(p.name)}</span>
          <span class="u-card-price">${fmt(p.price)} грн${discount ? ` <s>${fmt(p.oldPrice)} грн</s>` : ''}</span>
          ${(p.sizes && p.sizes.length) ? `<span class="u-card-sizes">${p.sizes.map(esc).join(' · ')}</span>` : ''}
        </a>
      </div>`;
  }

  // Пошук: назва, артикул, категорія, опис. Розуміє різні форми слова (куртка/куртки/куртку, штани/штанів).
  function norm(t) { return String(t || '').toLowerCase().replace(/ё/g, 'е').replace(/[’'`ʼ]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim(); }
  function stem(w) { return w.length >= 5 ? w.replace(/(ами|ями|ові|еві|ах|ях|ів|їв|ом|ем|ою|ею|ий|ій|а|я|и|і|ї|у|ю|е|о)$/u, '') : w; }
  // Артикул: без пробілів, дефісів і «#»; кириличні літери, схожі на латинські, прирівнюються (С02 = C02, WJ 150 = wj-150).
  const LOOK = { 'а': 'a', 'в': 'b', 'е': 'e', 'і': 'i', 'к': 'k', 'м': 'm', 'н': 'h', 'о': 'o', 'р': 'p', 'с': 'c', 'т': 't', 'у': 'y', 'х': 'x' };
  const skuKey = t => String(t || '').toLowerCase().replace(/[авеікмнорстух]/g, c => LOOK[c]).replace(/[^\p{L}\p{N}]+/gu, '');
  const hay = x => x._hay || (x._hay = ' ' + norm([x.name, x.sku, x.art, x.badge, (window.CATEGORIES || {})[x.cat], x.short, (x.sizes || []).join(' ')].join(' ')) + ' ');
  const sku = x => x._sku || (x._sku = skuKey(x.sku) + ' ' + skuKey(x.art));
  const hasWord = (x, w) => hay(x).includes(w) || (/\d/.test(w) && w.length > 1 && sku(x).includes(skuKey(w)));
  // ---- виправлення одруківок: відстань між словами (пропуск, зайва, інша чи переставлена літера)
  const KB = 'qwertyuiop[]asdfghjkl;\'zxcvbnm,.', KU = 'йцукенгшщзхїфівапролджєячсмитьбю';
  const RU = { 'свитер': 'светр', 'кофты': 'кофт', 'штаны': 'штан', 'шапки': 'шапк', 'мужск': 'чоловіч', 'женск': 'жін', 'зимняя': 'зим', 'зимние': 'зим', 'черн': 'чорн', 'бел': 'біл' };
  const RU_KEYS = Object.keys(RU);
  function dist(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return 9;
    let p2 = [], p1 = Array.from({ length: b.length + 1 }, (_, j) => j);
    for (let i = 1; i <= a.length; i++) {
      const c = [i]; let lo = i;
      for (let j = 1; j <= b.length; j++) {
        c[j] = Math.min(p1[j] + 1, c[j - 1] + 1, p1[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) c[j] = Math.min(c[j], p2[j - 2] + 1);
        lo = Math.min(lo, c[j]);
      }
      if (lo > max) return 9;
      p2 = p1; p1 = c;
    }
    return p1[b.length];
  }
  let vocab = null; const fixed = {};
  function fixWord(w, all) {
    if (w in fixed) return fixed[w];
    if (!vocab) { const m = {}; all.forEach(x => new Set(norm(x.name + ' ' + ((window.CATEGORIES || {})[x.cat] || '')).split(' ')).forEach(t => { if (t.length >= 4 && !/\d/.test(t)) { const s = stem(t); m[s] = (m[s] || 0) + 1; } })); vocab = Object.entries(m); }
    const near = q => { const max = q.length >= 7 ? 2 : 1; let best = null, bd = max + .5; for (const [t, n] of vocab) { const d = dist(q, t, max) - Math.min(n, 400) / 1000; if (d < bd) { bd = d; best = t; } } return best; };
    const kb = /^[a-z\[\];',.]+$/.test(w) ? stem([...w].map(c => KU[KB.indexOf(c)] || c).join('')) : '';
    return (fixed[w] = (kb && vocab.some(v => v[0].startsWith(kb)) ? kb : '') || near(w));
  }
  const matchProduct = window.matchProduct = function (p, q) {
    if (matchProduct._q !== q) {
      // Слова, яких немає в жодному товарі (наприклад, колір), не обнуляють пошук — враховуємо решту. Артикули (з цифрами) не відкидаємо.
      const words = norm(q).split(' ').filter(Boolean).map(stem), all = window.PRODUCTS || [];
      // Одруківки (22.12.2026): слово, якого немає в каталозі, замінюємо найближчим із назв і категорій («куртак» → «куртка», «rehnrf» → «куртка»)
      words.forEach((w, i) => { const r = RU_KEYS.find(k => w.startsWith(k)); if (r) { words[i] = w = RU[r]; } if (!/\d/.test(w) && w.length >= 4 && !all.some(x => hay(x).includes(w))) { const f = fixWord(w, all); if (f) words[i] = f; } });
      const known = words.filter(w => /\d/.test(w) || all.some(x => hay(x).includes(w)));
      const key = skuKey(q);
      matchProduct._q = q; matchProduct._w = known.length ? known : words; matchProduct._k = /\d/.test(key) && key.length > 1 ? key : '';
    }
    if (matchProduct._k && sku(p).includes(matchProduct._k)) return true;
    return matchProduct._w.every(w => hasWord(p, w));
  };
  // Знайдені товари: точний артикул — перший, далі артикули, що так починаються, потім решта
  window.searchProducts = function (list, q) {
    const key = skuKey(q), rank = p => { if (!key) return 2; const ks = sku(p).split(' '); return ks.includes(key) ? 0 : ks.some(k => k.startsWith(key)) ? 1 : 2; };
    return list.filter(p => matchProduct(p, q)).map((p, i) => [rank(p), i, p]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]);
  };

  // Підказки під рядком пошуку: показуються одразу під час набору (на всіх сторінках)
  function initSearch() {
    const forms = document.querySelectorAll('.u-search');
    if (!forms.length) return;
    forms.forEach(form => {
      const input = form.querySelector('input'); if (!input) return;
      const box = document.createElement('div'); box.className = 'u-sugg hidden'; box.setAttribute('role', 'listbox');
      form.appendChild(box);
      let t;
      const draw = () => {
        const q = input.value.trim();
        if (q.length < 2) { box.classList.add('hidden'); box.innerHTML = ''; return; }
        const hits = window.searchProducts(window.PRODUCTS || [], q);
        box.innerHTML = hits.length
          ? hits.slice(0, 6).map(p => `<a href="${esc(p.url)}" class="u-sugg-item" role="option"><img src="${esc(p.image)}" alt="" width="48" height="48" loading="lazy"><span><b>${esc(p.name)}</b><small>${esc(p.sku || '')}</small></span><em>${fmt(p.price)} грн</em></a>`).join('') +
            `<a href="/?q=${encodeURIComponent(q)}#catalog" class="u-sugg-all" data-all>Усі результати (${hits.length})</a>`
          : `<p class="u-sugg-none">Нічого не знайдено за запитом «${esc(q)}». Спробуйте інше слово або артикул.</p>`;
        box.classList.remove('hidden');
      };
      input.addEventListener('input', () => { clearTimeout(t); t = setTimeout(draw, 120); });
      input.addEventListener('focus', draw);
      input.addEventListener('keydown', e => { if (e.key === 'Escape') { box.classList.add('hidden'); input.blur(); } });
      document.addEventListener('click', e => { if (!form.contains(e.target)) box.classList.add('hidden'); });
      box.addEventListener('click', e => { if (e.target.closest('[data-all]') && form.dataset.local) { e.preventDefault(); form.requestSubmit(); } });
      form.addEventListener('submit', () => box.classList.add('hidden'));
      // Порожній запит не відправляємо
      form.addEventListener('submit', e => { if (!input.value.trim()) { e.preventDefault(); e.stopImmediatePropagation(); input.focus(); } }, true);
    });
    // Кнопка-лупа в шапці на телефоні відкриває рядок пошуку
    const btn = document.getElementById('searchBtn'), bar = document.getElementById('searchBar');
    if (btn && bar) btn.addEventListener('click', () => {
      const open = bar.classList.toggle('hidden') === false;
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) setTimeout(() => bar.querySelector('input').focus(), 30);
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initSearch); else initSearch();


  // Вивести картки в контейнер; повертає кількість показаних товарів
  window.renderProducts = function (container, { exclude = null, limit = 0, cat = '', brand = '', q = '', items = null } = {}) {
    if (!container) return 0;
    let list = items ? items.slice() : (window.PRODUCTS || []).filter(p => p.slug !== exclude && (!cat || p.cat === cat) && (!brand || (brand === 'none' ? !p.brand : p.brand === brand)) && (!q || window.matchProduct(p, q)));
    if (exclude && !cat) {
      // «Дивіться також»: спершу товари з тієї ж категорії
      const cur = (window.PRODUCTS || []).find(p => p.slug === exclude);
      if (cur) list = [...list.filter(p => p.cat === cur.cat), ...list.filter(p => p.cat !== cur.cat)];
    }
    if (limit) list = list.slice(0, limit);
    container.innerHTML = list.map(productCard).join('');
    if (window.lucide) lucide.createIcons();
    return list.length;
  };

  /* ==========================================================
     ГЛОБАЛЬНА ПІДТРИМКА ТЕМИ (СВІТЛА / СИНЯ)
     ========================================================== */
  window.applyTheme = function (isDark) {
    document.documentElement.classList.toggle('dark', isDark);
    try { localStorage.setItem('theme', isDark ? 'dark' : 'light'); } catch (e) {}
    const m = document.querySelector('meta[name="theme-color"]');
    if (m) m.content = isDark ? '#070D1E' : '#FFFFFF';
    const metaScheme = document.querySelector('meta[name="color-scheme"]');
    if (metaScheme) metaScheme.content = isDark ? 'dark' : 'only light';
    document.querySelectorAll('.js-theme-btn').forEach(btn => {
      const isThisDark = (btn.dataset.theme === 'dark');
      btn.setAttribute('aria-pressed', String(isThisDark === isDark));
    });
    if (window.lucide) lucide.createIcons();
  };

  function syncThemeUi() {
    const isDark = document.documentElement.classList.contains('dark');
    document.querySelectorAll('.js-theme-btn').forEach(btn => {
      const isThisDark = (btn.dataset.theme === 'dark');
      btn.setAttribute('aria-pressed', String(isThisDark === isDark));
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', syncThemeUi);
  } else {
    syncThemeUi();
  }

  document.addEventListener('click', function (e) {
    const btn = e.target.closest('.js-theme-btn');
    if (btn) {
      window.applyTheme(btn.dataset.theme === 'dark');
      return;
    }
    const sw = e.target.closest('.theme-switch');
    if (sw) {
      window.applyTheme(!document.documentElement.classList.contains('dark'));
    }
  });
})();


// ===== Новорічне оформлення (з 19.12.2026): сніг з перемикачем, пошук і висота шапки для нижнього меню =====
(function () {
  var NY_UNTIL = new Date(2027, 0, 15); // після цієї дати сніг сам вимикається
  function ready(f) { document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', f) : f(); }
  // Кнопка «Пошук» у нижньому меню: відкриває рядок пошуку в шапці
  document.addEventListener('click', function (e) {
    if (!e.target.closest('.js-bnav-search')) return;
    window.scrollTo({ top: 0, behavior: 'smooth' });
    var bar = document.getElementById('searchBar'), btn = document.getElementById('searchBtn');
    if (bar && bar.classList.contains('hidden') && btn) btn.click();
    setTimeout(function () { var i = bar && bar.querySelector('input'); if (i) i.focus(); }, 250);
  });
  ready(function () {
    // висота шапки — щоб рядок категорій каталогу прилипав одразу під нею
    var h = document.querySelector('.u-header');
    var setH = function () { if (h) document.documentElement.style.setProperty('--u-hdr', h.offsetHeight + 'px'); };
    setH(); window.addEventListener('resize', setH);
    if (new Date() > NY_UNTIL || !document.querySelector('.u-garland')) return;
    var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    var on = !reduce; try { var v = localStorage.getItem('u_snow'); if (v) on = v === '1'; } catch (e) {}
    // Перемикач снігу — не плаваюча кнопка (вона закривала текст), а пункт у футері й мобільному меню
    var btns = [];
    [document.querySelector('footer.u-footer .u-f-note'), document.getElementById('mobileMenu')].forEach(function (host) {
      if (!host) return;
      var b = document.createElement('button'); b.type = 'button'; b.className = 'u-snow-toggle';
      host.appendChild(b); btns.push(b);
    });
    var btn = { setAttribute: function (k, v) { btns.forEach(function (b) { b.setAttribute(k, v); b.textContent = v === 'true' ? '❄ Вимкнути сніг' : '❄ Увімкнути сніг'; }); }, addEventListener: function (ev, fn) { btns.forEach(function (b) { b.addEventListener(ev, fn); }); } };
    var cv = null, ctx, flakes = [], raf = 0, W = 0, H = 0, dpr = 1;
    function size() { dpr = Math.min(window.devicePixelRatio || 1, 2); W = innerWidth; H = innerHeight; cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); }
    function make(top) { return { x: Math.random() * W, y: top ? -10 : Math.random() * H, r: 1 + Math.random() * 2.6, s: .35 + Math.random() * .9, d: Math.random() * 6.28, o: .5 + Math.random() * .45 }; }
    function tick() {
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = '#ffffff'; ctx.shadowColor = 'rgba(80,130,190,.75)'; ctx.shadowBlur = 4; // колір задаємо щокадру: зміна розміру полотна скидає його на чорний
      for (var i = 0; i < flakes.length; i++) {
        var f = flakes[i]; f.y += f.s; f.d += .01; f.x += Math.sin(f.d) * .4;
        if (f.y > H + 5) flakes[i] = make(true);
        ctx.globalAlpha = f.o; ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, 6.283); ctx.fill();
      }
      raf = requestAnimationFrame(tick);
    }
    function start() {
      if (!cv) { cv = document.createElement('canvas'); cv.className = 'u-snow'; cv.setAttribute('aria-hidden', 'true'); document.body.appendChild(cv); ctx = cv.getContext('2d'); window.addEventListener('resize', function () { if (cv.style.display !== 'none') size(); }); }
      cv.style.display = ''; size();
      var n = W < 768 ? 35 : 70; flakes = []; for (var i = 0; i < n; i++) flakes.push(make(false));
      cancelAnimationFrame(raf); tick();
    }
    function stop() { cancelAnimationFrame(raf); if (cv) cv.style.display = 'none'; }
    function apply() { btn.setAttribute('aria-pressed', on ? 'true' : 'false'); on ? start() : stop(); }
    document.addEventListener('visibilitychange', function () { if (!on) return; document.hidden ? cancelAnimationFrame(raf) : (cancelAnimationFrame(raf), tick()); });
    btn.addEventListener('click', function () { on = !on; try { localStorage.setItem('u_snow', on ? '1' : '0'); } catch (e) {} apply(); });
    apply();
  });
})();


// ===== Обране й швидкий перегляд (етап 3 редизайну, 19.12.2026) =====
(function () {
  var KEY = 'u_fav', set = [];
  try { set = JSON.parse(localStorage.getItem(KEY) || '[]'); if (!Array.isArray(set)) set = []; } catch (e) { set = []; }
  function save() { try { localStorage.setItem(KEY, JSON.stringify(set)); } catch (e) {} }
  function paint() {
    var n = set.length;
    document.querySelectorAll('.js-fav-n').forEach(function (el) { el.textContent = n; el.hidden = !n; el.classList.toggle('hidden', !n); });
    document.querySelectorAll('.js-fav').forEach(function (b) { var on = set.indexOf(b.dataset.fav) >= 0; b.classList.toggle('is-on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); b.setAttribute('aria-label', on ? 'Прибрати з обраного' : 'Додати в обране'); });
  }
  window.UrbanFav = {
    has: function (s) { return set.indexOf(s) >= 0; },
    list: function () { return set.slice(); },
    toggle: function (s) { var i = set.indexOf(s); if (i >= 0) set.splice(i, 1); else set.unshift(s); set = set.slice(0, 200); save(); paint(); document.dispatchEvent(new CustomEvent('urban:fav', { detail: { slug: s, on: i < 0 } })); return i < 0; }
  };
  var esc = function (t) { return String(t == null ? '' : t).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var fmt = function (n) { return Number(n).toLocaleString('uk-UA').replace(/\u00a0/g, ' '); };
  var HEART = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 21s-7.5-4.6-9.6-9.2C.9 8.4 3 4.5 6.8 4.5c2.1 0 3.6 1.1 5.2 3 1.6-1.9 3.1-3 5.2-3 3.8 0 5.9 3.9 4.4 7.3C19.5 16.4 12 21 12 21z"/></svg>';
  var qv, ov, last;
  function ensure() {
    qv = document.getElementById('qv'); ov = document.getElementById('qvOverlay');
    if (!qv) { qv = document.createElement('div'); qv.id = 'qv'; qv.className = 'sw-qv'; qv.setAttribute('role', 'dialog'); qv.setAttribute('aria-modal', 'true'); qv.setAttribute('aria-label', 'Швидкий перегляд'); document.body.appendChild(qv); }
    if (!ov) { ov = document.createElement('div'); ov.id = 'qvOverlay'; ov.className = 'sw-fov'; ov.hidden = true; document.body.appendChild(ov); }
    ov.onclick = close;
  }
  function close() { if (!qv) return; qv.classList.remove('is-open'); qv.setAttribute('aria-hidden', 'true'); ov.hidden = true; document.body.style.overflow = ''; if (last) last.focus({ preventScroll: true }); }
  function open(slug, btn) {
    var p = (window.PRODUCTS || []).find(function (x) { return x.slug === slug; }); if (!p) return;
    ensure(); last = btn;
    var cats = window.CATEGORIES || {}, imgs = [p.image].concat(p.image2 ? [p.image2] : []), sizes = p.sizes || [];
    var one = sizes.length === 1;
    qv.innerHTML = '<button type="button" class="sw-x sw-qv-x" aria-label="Закрити">×</button>' +
      '<div class="sw-qv-gal"><img class="sw-qv-main" src="' + esc(imgs[0]) + '" alt="' + esc(p.name) + '" width="1000" height="1000">' +
      (imgs.length > 1 ? '<div class="sw-qv-th">' + imgs.map(function (u, i) { return '<button type="button" data-img="' + esc(u) + '"' + (i ? '' : ' class="is-on"') + '><img src="' + esc(u) + '" alt="" width="80" height="80"></button>'; }).join('') + '</div>' : '') + '</div>' +
      '<div class="sw-qv-info"><span class="sw-qv-cat">' + esc(cats[p.cat] || '') + '</span><h3 class="sw-qv-name">' + esc(p.name) + '</h3>' +
      '<span class="sw-qv-art">Артикул: ' + esc(p.art || p.sku) + '</span>' +
      '<div class="sw-qv-price">' + fmt(p.price) + ' грн' + (p.oldPrice && p.oldPrice > p.price ? ' <s>' + fmt(p.oldPrice) + ' грн</s>' : '') + '</div>' +
      (sizes.length ? '<div class="sw-qv-sz-h">Розмір</div><div class="sw-qv-sizes">' + sizes.map(function (s) { return '<button type="button" class="sw-qv-sz' + (one ? ' is-on' : '') + '" data-qsize="' + esc(s) + '">' + esc(s) + '</button>'; }).join('') + '</div><p class="sw-qv-err" hidden>Оберіть розмір</p>' : '') +
      '<div class="sw-qv-act"><button type="button" class="sw-btn sw-btn-dark sw-qv-add">Додати в кошик</button><button type="button" class="u-fav js-fav sw-qv-fav" data-fav="' + esc(p.slug) + '">' + HEART + '</button></div>' +
      '<a class="sw-qv-more" href="' + esc(p.url) + '">Детальніше про товар, розмірна сітка →</a>' +
      '<ul class="sw-qv-perks"><li>Примірка перед оплатою</li><li>Нова Пошта 1–3 дні</li><li>Обмін і повернення 14 днів</li></ul></div>';
    paint();
    qv.classList.add('is-open'); qv.setAttribute('aria-hidden', 'false'); ov.hidden = false; document.body.style.overflow = 'hidden';
    var x = qv.querySelector('.sw-qv-x'); x.onclick = close; setTimeout(function () { x.focus(); }, 30);
    qv.onclick = function (e) {
      var t = e.target.closest('[data-img]'); if (t) { qv.querySelector('.sw-qv-main').src = t.dataset.img; qv.querySelectorAll('[data-img]').forEach(function (b) { b.classList.toggle('is-on', b === t); }); return; }
      var z = e.target.closest('.sw-qv-sz'); if (z) { qv.querySelectorAll('.sw-qv-sz').forEach(function (b) { b.classList.toggle('is-on', b === z); }); var er = qv.querySelector('.sw-qv-err'); if (er) er.hidden = true; return; }
      if (e.target.closest('.sw-qv-add')) {
        var on = qv.querySelector('.sw-qv-sz.is-on'), size = on ? on.dataset.qsize : '';
        if (sizes.length > 1 && !size) { var er2 = qv.querySelector('.sw-qv-err'); if (er2) er2.hidden = false; return; }
        if (window.UrbanCart) { window.UrbanCart.add(p.slug, 1, size); close(); }
        else location.href = p.url;
      }
    };
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && qv && qv.classList.contains('is-open')) close(); });
  document.addEventListener('click', function (e) {
    var f = e.target.closest('.js-fav'); if (f) { e.preventDefault(); e.stopPropagation(); window.UrbanFav.toggle(f.dataset.fav); return; }
    var q = e.target.closest('.js-qv'); if (q) { e.preventDefault(); open(q.dataset.qv, q); return; }
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', paint); else paint();
  window.UrbanQuickView = { open: open, close: close };
})();


// ===== Нещодавно переглянуті (етап 4 редизайну, 19.12.2026) =====
(function () {
  var KEY = 'u_seen';
  function get() { try { var a = JSON.parse(localStorage.getItem(KEY) || '[]'); return Array.isArray(a) ? a : []; } catch (e) { return []; } }
  window.UrbanSeen = {
    add: function (slug) { var a = get().filter(function (s) { return s !== slug; }); a.unshift(slug); try { localStorage.setItem(KEY, JSON.stringify(a.slice(0, 24))); } catch (e) {} },
    items: function () { var all = window.PRODUCTS || [], by = {}; all.forEach(function (p) { by[p.slug] = p; }); return get().map(function (s) { return by[s]; }).filter(Boolean); }
  };
})();

// ===== Перший дотик = натискання (20.12.2026) =====
// На деяких телефонах (iPhone) перший дотик до кнопки сприймається як «наведення», і натискання спрацьовує лише з другого разу.
// Якщо після короткого дотику без прокрутки браузер сам не надіслав натискання — натискаємо елемент одразу. Якщо надіслав — нічого не робимо (без дублів).
(function () {
  if (!('ontouchstart' in window)) return;
  var SEL = 'a[href], button, [role="button"], summary, label, .size-btn, .sw-fp-chip, .sw-chip, .cat-chip, .js-fav, .js-qv, [data-add-to-cart], [data-size]';
  var st = null, timer = 0, pending = null;
  document.addEventListener('touchstart', function (e) {
    if (e.touches.length !== 1) { st = null; return; }
    var t = e.touches[0], el = e.target.closest && e.target.closest(SEL);
    st = el ? { el: el, x: t.clientX, y: t.clientY, time: Date.now(), sy: window.scrollY } : null;
  }, { passive: true, capture: true });
  document.addEventListener('touchmove', function (e) {
    if (!st) return; var t = e.touches[0];
    if (Math.abs(t.clientX - st.x) > 10 || Math.abs(t.clientY - st.y) > 10) st = null;
  }, { passive: true, capture: true });
  document.addEventListener('touchend', function () {
    if (!st) return; var s = st; st = null;
    if (Date.now() - s.time > 700 || Math.abs(window.scrollY - s.sy) > 4) return;
    var el = s.el; if (el.disabled || el.closest('input, textarea, select') || el.tagName === 'SELECT') return;
    clearTimeout(timer); pending = el;
    timer = setTimeout(function () { if (pending === el && document.contains(el)) { pending = null; el.click(); } }, 380);
  }, { passive: true, capture: true });
  // справжнє натискання прийшло — запасне не потрібне
  document.addEventListener('click', function (e) { if (pending && (pending === e.target || pending.contains(e.target) || e.target.contains(pending))) { clearTimeout(timer); pending = null; } }, true);
})();
