# -*- coding: utf-8 -*-
"""Сторінка товару URBAN у стилі fashion-магазину: галерея зліва, покупка справа, акордеони."""
import html, json, re
from layout import header, footer, FONT
import brands as BR

e = lambda s: html.escape(str(s), quote=True)
import os as _os
try:
    PREPAY = int(json.load(open(_os.path.join(_os.path.dirname(__file__), 'data', 'settings.json'), encoding='utf-8')).get('prepay', 150))
except Exception:
    PREPAY = 150
fmt = lambda n: f'{n:,}'.replace(',', ' ')

def head(tpl, p, ver, img, cats, short):
    h = tpl[:tpl.index('<body')]
    url = f'https://urbangrid.com.ua/products/{p["slug"]}/'
    desc = f'{p["name"]}. {p["material"]}. Утеплювач: {p["fill"]}. {fmt(p["price"])} грн, товар оплачуєте після примірки, доставка Новою Поштою.'
    h = re.sub(r'<title>.*?</title>', f'<title>{e(p["name"])} — {fmt(p["price"])} грн | URBAN</title>', h)
    h = re.sub(r'<meta name="description" content=".*?">', f'<meta name="description" content="{e(desc)}">', h)
    h = h.replace('<meta name="theme-color" content="#1D4ED8">', '<meta name="theme-color" content="#111111">')
    h = re.sub(r'<link rel="canonical" href=".*?">', f'<link rel="canonical" href="{url}">', h)
    h = re.sub(r'<meta property="og:title" content=".*?">', f'<meta property="og:title" content="{e(p["name"])} — {fmt(p["price"])} грн">', h)
    h = re.sub(r'<meta property="og:description" content=".*?">', f'<meta property="og:description" content="{e(short)}. Товар оплачуєте після примірки.">', h)
    h = re.sub(r'<meta property="og:image" content=".*?">', f'<meta property="og:image" content="https://urbangrid.com.ua{img(p)}">', h)
    h = re.sub(r'<meta property="og:url" content=".*?">', f'<meta property="og:url" content="{url}">', h)
    h = re.sub(r"fbq\('track', 'ViewContent', \{.*?\}\);",
               "fbq('track', 'ViewContent', " + json.dumps({'content_ids': [p['sku']], 'content_type': 'product', 'content_name': p['name'], 'value': p['price'], 'currency': 'UAH'}, ensure_ascii=False) + ");", h)
    h = re.sub(r'hn20261017-v\d+', ver, h)
    h = h.replace('<link rel="stylesheet" href="/assets/tw.css', FONT + '\n  <link rel="stylesheet" href="/assets/tw.css', 1)
    h = h.replace(f'<script src="/assets/cart.js?v={ver}" defer></script>', f'<script src="/assets/cart.js?v={ver}" defer></script>\n  <script src="/assets/size.js?v={ver}" defer></script>\n  <script src="/assets/product.js?v={ver}" defer></script>')
    # Список усіх товарів потрібен сторінці товару лише для кошика й «Вам може сподобатись» — вантажимо його після показу сторінки
    h = h.replace(f'<script src="/assets/products.js?v={ver}"></script>', f'<script src="/assets/products.js?v={ver}" defer></script>', 1)
    h = h.replace('</head>', ld_json(p, img, cats, url, desc) + '\n</head>', 1)
    return h

def ld_json(p, img, cats, url, desc):
    """Розмітка для Google (19.12.2026): товар, ціна, наявність, умови повернення, хлібні крихти. Лише справжні дані."""
    n = p.get('_nimg', 1)
    prod = {'@context': 'https://schema.org', '@type': 'Product', 'name': p['name'], 'description': desc,
            'image': [f'https://urbangrid.com.ua{img(p, i)}' for i in range(1, min(n, 6) + 1)],
            'sku': str(p['sku']), 'mpn': str(p.get('art') or p['sku']), 'category': cats[p['cat']][1] if p['cat'] in cats else '',
            'url': url,
            'offers': {'@type': 'Offer', 'url': url, 'priceCurrency': 'UAH', 'price': str(p['price']),
                       'availability': 'https://schema.org/OutOfStock' if p.get('hidden') else 'https://schema.org/InStock',
                       'itemCondition': 'https://schema.org/NewCondition',
                       'seller': {'@type': 'Organization', 'name': 'URBAN'},
                       'hasMerchantReturnPolicy': {'@type': 'MerchantReturnPolicy', 'applicableCountry': 'UA',
                                                   'returnPolicyCategory': 'https://schema.org/MerchantReturnFiniteReturnWindow',
                                                   'merchantReturnDays': 14, 'returnMethod': 'https://schema.org/ReturnByMail'}}}
    if p.get('brand'):
        prod['brand'] = {'@type': 'Brand', 'name': BR.name(p['brand'])}
    if not prod['category']:
        prod.pop('category')
    crumbs = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Головна', 'item': 'https://urbangrid.com.ua/'},
        {'@type': 'ListItem', 'position': 2, 'name': cats[p['cat']][1] if p['cat'] in cats else 'Каталог', 'item': f'https://urbangrid.com.ua/?cat={p["cat"]}'},
        {'@type': 'ListItem', 'position': 3, 'name': p['name'], 'item': url}]}
    j = lambda o: json.dumps(o, ensure_ascii=False).replace('</', '<\\/')
    return f'  <script type="application/ld+json">{j(prod)}</script>\n  <script type="application/ld+json">{j(crumbs)}</script>'

def acc(title, body, open_=False):
    return f'<details class="u-acc"{" open" if open_ else ""}><summary>{e(title)}<i data-lucide="plus" class="w-4 h-4"></i></summary><div class="u-acc-body">{body}</div></details>'

JACKET_SVG = ('<svg class="u-szj-svg" viewBox="0 0 320 300" role="img" aria-label="Схема замірів куртки: 1 — від плеча до плеча, 2 — ширина грудей, 3 — довжина рукава, 4 — довжина по замку">'
  '<defs><marker id="ua" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#111111"/></marker></defs>'
  '<g fill="#fff" stroke="#9a9a9a" stroke-width="2" stroke-linejoin="round">'
  '<path d="M120 36 Q160 4 200 36 L206 62 Q160 48 114 62 Z"/>'
  '<path d="M114 62 L84 72 Q66 80 64 104 L48 262 Q47 270 56 271 L76 272 Q84 272 85 264 L100 124 L102 258 Q102 266 110 266 L210 266 Q218 266 218 258 L220 124 L235 264 Q236 272 244 272 L264 271 Q273 270 272 262 L256 104 Q254 80 236 72 L206 62 Q160 48 114 62 Z"/>'
  '</g><g stroke="#d8d8d8" stroke-width="1.4" fill="none">'
  + ''.join(f'<path d="M102 {y} L218 {y}"/>' for y in range(92, 262, 20)) +
  '<path d="M134 186 L130 226 M186 186 L190 226" stroke="#9a9a9a" stroke-width="2"/></g>'
  '<g stroke="#111111" stroke-width="3" fill="none" marker-start="url(#ua)" marker-end="url(#ua)">'
  '<path d="M86 70 L234 70"/><path d="M104 118 L216 118"/><path d="M70 82 L52 262"/><path d="M160 60 L160 262"/></g>'
  '<g font-family="Unbounded, Arial, sans-serif" font-size="13" font-weight="700" text-anchor="middle">'
  + ''.join(f'<circle cx="{x}" cy="{y}" r="11" fill="#fff" stroke="#121212" stroke-width="1.5"/><text x="{x}" y="{y + 4.5}" fill="#121212">{n}</text>' for n, x, y in [(1, 124, 70), (2, 136, 118), (3, 60, 172), (4, 160, 196)]) +
  '</g></svg>')

OUT_BOX = ('<div class="u-gone"><b>Зараз немає в наявності</b><p>Цю модель розібрали. Подивіться схожі нижче або напишіть нам — підкажемо, коли зʼявиться.</p>'
           '<a href="https://t.me/+380974524435" target="_blank" rel="noopener" class="u-btn-main">Написати в Telegram</a></div>')

def body(p, *a, **k):
    s = _body(p, *a, **k)
    if p.get('hidden'):   # 22.12.2026: немає в наявності — сторінка лишається (реклама, Google), але замовити не можна
        s = re.sub(r'<p class="u-stock">.*?</p>', '', s, count=1, flags=re.S)
        s = re.sub(r'<div id="sizes" class="u-sizes.*?(?=<div class="u-ship">)', lambda m: OUT_BOX, s, count=1, flags=re.S)
        s = re.sub(r'<section id="orderForm".*?</section>', '', s, count=1, flags=re.S)
        s = re.sub(r'<div id="stickyBar".*?</div>\s*<button.*?</button>\s*</div>', '', s, count=1, flags=re.S)
    return s

def _body(p, n_img, img, cats, specs, faq, chart=None):
    cat_title = cats[p['cat']][0]
    _FP, _LZ = 'fetchpriority="high"', 'loading="lazy"'
    slides = ''.join(f'<div class="u-g-slide"><img src="{img(p, i)}" alt="{e(p["name"])} — фото {i}" width="1000" height="1000" {_FP if i == 1 else _LZ}></div>' for i in range(1, n_img + 1))
    thumbs = ''.join(f'<button type="button" class="u-g-thumb{" on" if i == 1 else ""}" data-thumb="{i-1}" aria-label="Фото {i}"><img src="{img(p, i)}" alt="" loading="lazy"></button>' for i in range(1, n_img + 1)) if n_img > 1 else ''
    sizes = ''.join(f'<button type="button" class="size-btn" data-size="{e(s)}" aria-pressed="false">{e(s)}</button>' for s in p['sizes'])
    feats = ''.join(f'<li>{e(f)}</li>' for f in p['feats'])
    spec_rows = ''.join(f'<tr><td>{e(a)}</td><td>{e(b)}</td></tr>' for a, b in specs)
    faq_html = ''.join(acc(q, f'<p>{a}</p>') for q, a in faq)
    size_table = ''
    if p.get('_chart'):
        # Розмірна сітка від постачальника (картинка з MyDrop) — точні заміри саме цієї моделі
        src = f"/assets/img/sz/{p['_chart']}.webp"
        size_table = (f'<figure class="u-szimg"><a href="{src}" target="_blank" rel="noopener"><img src="{src}" alt="Розмірна сітка: {e(p["name"])}" loading="lazy"></a>'
                      '<figcaption>Розмірна сітка цієї моделі від виробника. Натисніть, щоб збільшити.</figcaption></figure>')
    elif chart and len(chart) > 3 and chart[3] == 'jacket':
        hd, rows, note, _, have = chart
        dim = lambda j: '' if hd[j] in have else ' class="off"'
        size_table = ('<div class="u-szj">' + JACKET_SVG + '<div class="u-sizetable-wrap"><table class="u-sizetable u-sizetable-j"><thead><tr>'
                      + ''.join(f'<th{dim(j) if j else ""}>{e(x)}</th>' for j, x in enumerate(hd)) + '</tr></thead><tbody>'
                      + ''.join('<tr>' + ''.join(f'<td{dim(j) if j else ""}>{e(c)}</td>' for j, c in enumerate(r)) + '</tr>' for r in rows)
                      + f'</tbody></table></div></div><p class="u-muted">{e(note)}</p>')
    elif chart:
        hd, rows, note = chart[:3]
        size_table = ('<div class="u-sizetable-wrap"><table class="u-sizetable"><thead><tr>' + ''.join(f'<th>{e(x)}</th>' for x in hd) + '</tr></thead><tbody>'
                      + ''.join('<tr>' + ''.join(f'<td>{e(c)}</td>' for c in r) + '</tr>' for r in rows) + f'</tbody></table></div><p class="u-muted">{e(note)}</p>')
    return f'''<body class="u-theme u-pdp bg-white text-slate-800 font-sans antialiased">

  {header()}

  <main id="top">
    <nav class="u-crumbs" aria-label="Навігація"><a href="/">Головна</a><span>/</span><a href="/?cat={p['cat']}#catalog">{e(cat_title)}</a><span>/</span><b>{e(p['name'])}</b></nav>

    <section class="u-pdp-grid">
      <!-- Галерея -->
      <div class="u-gallery">
        <div class="u-g-main">
          <div id="galleryTrack" class="u-g-track">{slides}</div>
          <span class="u-g-badge">{e(p['badge'])}</span>
          <button type="button" id="gZoom" class="u-g-zoom" aria-label="Збільшити фото"><i data-lucide="maximize-2" class="w-4 h-4"></i></button>
          {'<button type="button" id="gPrev" class="u-g-arrow l" aria-label="Попереднє фото"><i data-lucide="chevron-left" class="w-5 h-5"></i></button><button type="button" id="gNext" class="u-g-arrow r" aria-label="Наступне фото"><i data-lucide="chevron-right" class="w-5 h-5"></i></button>' if n_img > 1 else ''}
          <div id="galleryDots" class="u-g-dots"></div>
        </div>
        {f'<div class="u-g-thumbs">{thumbs}</div>' if thumbs else ''}
      </div>

      <!-- Покупка -->
      <div class="u-buy">
        <p class="u-buy-kicker">{('<a href="/?brand=' + p['brand'] + '#catalog" class="u-buy-brand">' + e(BR.name(p['brand'])) + '</a> · ') if p.get('brand') else ''}{e(cat_title)}</p>
        <h1 class="u-buy-title">{e(p['name'])}</h1>
        <p class="u-buy-sku">Артикул: {e(p['art'])}</p>
        <p class="u-buy-price">{fmt(p['price'])} грн</p>
        <p class="u-stock"><span class="u-stock-dot" aria-hidden="true"></span><b>В наявності</b>{('<span>розміри: ' + ' · '.join(e(x) for x in p['sizes']) + '</span>') if p['sizes'] else ''}</p>

        <div id="sizes" class="u-sizes scroll-mt-24">
          <div class="u-sizes-head"><span>Розмір</span><a href="#sizeInfo" class="u-link" onclick="document.getElementById('sizeInfo').open=true">Таблиця розмірів</a></div>
          <div class="size-grid" role="radiogroup" aria-label="Розмір">{sizes}</div>
          <p class="js-size-error hidden u-err">Будь ласка, оберіть розмір</p>
        </div>

        <div id="buyBox" class="u-buy-btns">
          <button type="button" data-add-to-cart="{e(p['slug'])}" class="u-btn-main">Додати в кошик</button>
          <button type="button" class="u-fav js-fav u-buy-fav" data-fav="{e(p['slug'])}" aria-pressed="false" aria-label="Додати в обране"><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M12 21s-7.5-4.6-9.6-9.2C.9 8.4 3 4.5 6.8 4.5c2.1 0 3.6 1.1 5.2 3 1.6-1.9 3.1-3 5.2-3 3.8 0 5.9 3.9 4.4 7.3C19.5 16.4 12 21 12 21z"/></svg></button>
          <a href="#orderForm" class="js-need-size u-btn-line">Купити в 1 клік</a>
        </div>

        {('<p class="u-origin"><i data-lucide="shield-check" class="w-5 h-5"></i><span><b>Оригінал ' + e(BR.name(p['brand'])) + '.</b> Походження підтверджено постачальником' + ((': ' + e(p['proof'].get('proof'))) if p.get('proof') and p['proof'].get('proof') else '') + '.</span></p>') if p.get('origin') == 'original' else ''}
        <div class="u-ship"><i data-lucide="truck" class="w-5 h-5"></i><div><b>Доставка Новою Поштою — {PREPAY} грн</b><span>Оплачуєте наперед, товар — після примірки у відділенні. Отримаєте орієнтовно <b class="js-eta">за 1–3 дні</b>.</span></div></div>
        <ul class="u-perks">
          <li><i data-lucide="wallet" class="w-5 h-5"></i><span><b>Оплата товару після примірки</b> — доставку оплачуєте наперед</span></li>
          <li><i data-lucide="truck" class="w-5 h-5"></i><span><b>Доставка 1–3 дні</b> по всій Україні, відправка в день замовлення</span></li>
          <li><i data-lucide="rotate-cw" class="w-5 h-5"></i><span><b>Обмін і повернення 14 днів</b>, якщо річ не підійшла</span></li>
        </ul>

        <div class="u-accs">
          {acc('Опис', f'<ul class="u-list">{feats}</ul><p>{e(p["material"])}. Сезон: {e(p["season"])}.</p>', True)}
          {acc('Характеристики', f'<table class="u-specs"><tbody id="specsTable">{spec_rows}</tbody></table>')}
          <details class="u-acc" id="sizeInfo"><summary>Таблиця розмірів<i data-lucide="plus" class="w-4 h-4"></i></summary><div class="u-acc-body">{size_table}{'' if p['fit'] == 'Стандартна розмірна сітка' else '<p><b>Посадка цієї моделі:</b> ' + e(p['fit']) + '.</p>'}<p>Не впевнені — напишіть свій зріст і вагу в <a class="u-link" href="https://t.me/+380974524435" target="_blank" rel="noopener">Telegram</a> або <a class="u-link" href="viber://chat?number=%2B380974524435">Viber</a>, підкажемо за кілька хвилин.</p></div></details>
          {acc('Доставка та оплата', '<p>Відправляємо Новою Поштою в день замовлення або наступного дня, доставка 1–3 дні.</p><p><b>Оплата:</b> доставку (150 грн) оплачуєте наперед — так ми впевнені, що посилку заберуть, і можемо тримати низькі ціни. За товар платите тільки після огляду й примірки у відділенні Нової Пошти.</p>')}
          {acc('Обмін і повернення', '<p>Протягом 14 днів згідно із Законом «Про захист прав споживачів», якщо річ не була у вжитку і збережено бирки. Детальніше — <a href="#returnModal" class="js-open-modal u-link">умови повернення</a>.</p>')}
        </div>
      </div>
    </section>

    <!-- Швидке замовлення -->
    <section id="orderForm" class="u-order scroll-mt-16">
      <div class="u-order-box">
        <h2 class="u-h2">Купити в 1 клік</h2>
        <p class="u-muted">Залиште контакти — менеджер підтвердить замовлення. За товар платите тільки після примірки.</p>
        <div class="u-order-item">
          <img src="{img(p)}" alt="{e(p['name'])}">
          <div><b>{e(p['name'])}</b><span>Арт. {e(p['art'])} • Розмір: <span class="js-size-label">не обрано</span></span></div>
          <strong>{fmt(p['price'])} грн</strong>
        </div>
        <form id="orderFormEl" class="u-form" novalidate>
          <input type="text" name="website" tabindex="-1" autocomplete="off" class="hidden" aria-hidden="true">
          <div><span class="u-label">Розмір *</span><div class="size-grid" role="radiogroup" aria-label="Розмір">{sizes}</div><p class="js-error hidden u-err" data-for="size">Оберіть розмір</p></div>
          <label><span class="u-label">Імʼя *</span><input type="text" id="fFirstName" name="firstName" autocomplete="given-name" class="u-input" placeholder="Тарас"><p class="js-error hidden u-err" data-for="firstName">Вкажіть імʼя</p></label>
          <label><span class="u-label">Прізвище *</span><input type="text" id="fLastName" name="lastName" autocomplete="family-name" class="u-input" placeholder="Шевченко"><p class="js-error hidden u-err" data-for="lastName">Вкажіть прізвище</p></label>
          <label><span class="u-label">Телефон *</span><input type="tel" id="fPhone" name="phone" inputmode="tel" autocomplete="tel" class="js-phone-mask u-input" placeholder="+38 (0__) ___-__-__"><p class="js-error hidden u-err" data-for="phone">Введіть номер у форматі +38 (0XX) XXX-XX-XX</p></label>
          <div class="u-rel"><span class="u-label">Місто *</span><input type="text" id="fCity" name="npCity" autocomplete="off" class="u-input" placeholder="Почніть вводити назву міста"><ul class="np-list u-np hidden" data-for="npCity"></ul></div>
          <div class="u-rel"><span class="u-label">Відділення Нової Пошти *</span><input type="text" id="fWarehouse" name="npWarehouse" autocomplete="off" disabled class="u-input" placeholder="Спершу оберіть місто"><ul class="np-list u-np hidden" data-for="npWarehouse"></ul><p class="js-error hidden u-err" data-for="npCity">Вкажіть місто та відділення (поштомати недоступні)</p></div>
          <div id="payChoice1"></div>
          <label><span class="u-label">Коментар</span><textarea id="fComment" name="comment" rows="2" class="u-input" placeholder="Побажання до замовлення"></textarea></label>
          <button type="submit" id="submitBtn" class="u-btn-main"><span class="btn-text">Підтвердити замовлення</span><span class="btn-loader hidden">Відправляємо…</span></button>
          <p class="u-muted u-center">Натискаючи кнопку, ви погоджуєтесь з <a href="#privacyModal" class="js-open-modal u-link">політикою конфіденційності</a></p>
        </form>
      </div>
    </section>

    <!-- Відгуки (лише справжні) -->
    <section id="reviews" class="hidden u-wrap">
      <h2 class="u-h2">Відгуки <span id="ratingValue"></span> <small id="ratingCount" class="u-muted"></small></h2>
      <div id="reviewsGrid" class="u-reviews"></div>
    </section>

    <!-- Вам може сподобатись -->
    <section id="related" class="hidden u-wrap">
      <div class="u-row-head"><h2 class="u-h2">Схожі товари</h2><a href="/#catalog" class="u-link">Увесь каталог</a></div>
      <div id="relatedGrid"></div>
    </section>

    <!-- Нещодавно переглянуті (етап 4) -->
    <section id="seen" class="hidden u-wrap">
      <div class="u-row-head"><h2 class="u-h2">Нещодавно переглянуті</h2></div>
      <div id="seenGrid" class="u-rail"></div>
    </section>

    <!-- Питання й відгук -->
    <section id="feedback" class="u-wrap u-narrow">
      <h2 class="u-h2">Питання про товар</h2>
      {faq_html}
      <div class="u-fb">
        <div class="u-fb-tabs" role="tablist"><button type="button" class="fb-tab on" data-tab="question" role="tab" aria-selected="true">Поставити запитання</button><button type="button" class="fb-tab" data-tab="review" role="tab" aria-selected="false">Залишити відгук</button></div>
        <form id="questionForm" class="fb-form u-form" data-type="question" novalidate>
          <input type="text" name="website" tabindex="-1" autocomplete="off" class="hidden" aria-hidden="true">
          <label><span class="u-label">Імʼя *</span><input type="text" name="name" class="u-input"><p class="fb-error hidden u-err" data-for="name">Вкажіть імʼя</p></label>
          <label><span class="u-label">Телефон *</span><input type="tel" name="phone" inputmode="tel" class="js-phone-mask u-input" placeholder="+38 (0__) ___-__-__"><p class="fb-error hidden u-err" data-for="phone">Вкажіть коректний номер</p></label>
          <label><span class="u-label">Запитання *</span><textarea name="text" rows="3" maxlength="1000" class="u-input"></textarea><p class="fb-error hidden u-err" data-for="text">Вкажіть запитання</p></label>
          <button type="submit" class="fb-submit u-btn-line">Надіслати запитання</button>
        </form>
        <form id="reviewForm" class="fb-form u-form hidden" data-type="review" novalidate>
          <input type="text" name="website" tabindex="-1" autocomplete="off" class="hidden" aria-hidden="true">
          <input type="hidden" name="rating" value="0">
          <div><span class="u-label">Оцінка *</span><div id="starPicker" class="u-starpick"></div><p class="fb-error hidden u-err" data-for="rating">Оберіть оцінку</p></div>
          <label><span class="u-label">Імʼя *</span><input type="text" name="name" class="u-input"><p class="fb-error hidden u-err" data-for="name">Вкажіть імʼя</p></label>
          <label><span class="u-label">Місто</span><input type="text" name="city" class="u-input"></label>
          <label><span class="u-label">Відгук *</span><textarea name="text" rows="3" maxlength="1000" class="u-input"></textarea><p class="fb-error hidden u-err" data-for="text">Напишіть хоча б кілька слів</p></label>
          <label><span class="u-label">Телефон або номер ТТН</span><input type="text" name="contact" class="u-input"><small class="u-muted">Не публікується, лише для підтвердження покупки</small></label>
          <button type="submit" class="fb-submit u-btn-line">Надіслати відгук</button>
        </form>
      </div>
    </section>
  </main>

  {footer()}

  <div id="stickyBar" class="u-sticky md:hidden translate-y-full">
    <div><span class="js-size-label-sticky">Розмір не обрано</span><b>{fmt(p['price'])} грн</b></div>
    <button type="button" data-add-to-cart="{e(p['slug'])}" class="u-btn-main">У кошик</button>
  </div>

  <button id="toTop" class="u-totop opacity-0 pointer-events-none" aria-label="Вгору"><i data-lucide="arrow-up" class="w-5 h-5"></i></button>

  <div id="successModal" class="modal fixed inset-0 z-50 hidden items-center justify-center p-4 bg-black/60" role="dialog" aria-modal="true"><div class="u-modal"><h3>Дякуємо за замовлення!</h3><p>Менеджер звʼяжеться з вами найближчим часом.</p><div id="successPay"></div><button type="button" class="js-close-modal u-btn-main">Зрозуміло</button></div></div>
  <div id="feedbackModal" class="modal fixed inset-0 z-50 hidden items-center justify-center p-4 bg-black/60" role="dialog" aria-modal="true"><div class="u-modal"><h3>Дякуємо!</h3><p id="feedbackModalText">Повідомлення надіслано.</p><button type="button" class="js-close-modal u-btn-main">Закрити</button></div></div>
  <div id="privacyModal" class="modal fixed inset-0 z-50 hidden items-center justify-center p-4 bg-black/60" role="dialog" aria-modal="true"><div class="u-modal"><h3>Політика конфіденційності</h3><p>Ми збираємо лише імʼя, телефон і дані доставки, щоб виконати ваше замовлення. Дані передаються тільки службі доставки (Нова Пошта) і нікому більше. Ви можете попросити видалити свої дані, звернувшись до менеджера.</p><button type="button" class="js-close-modal u-btn-main">Зрозуміло</button></div></div>
  <div id="returnModal" class="modal fixed inset-0 z-50 hidden items-center justify-center p-4 bg-black/60" role="dialog" aria-modal="true"><div class="u-modal"><h3>Обмін і повернення 14 днів</h3><p>Згідно із Законом України «Про захист прав споживачів» ви можете обміняти або повернути річ протягом 14 днів, якщо вона не була у вжитку, без слідів носіння і з бирками. Напишіть або зателефонуйте нам: <a href="tel:+380974524435" class="u-link">+38 (097) 452-44-35</a>.</p><button type="button" class="js-close-modal u-btn-main">Зрозуміло</button></div></div>

  <script>
    window.PRODUCT = {json.dumps({'slug': p['slug'], 'name': p['name'], 'sku': p['sku'], 'art': p['art'], 'price': p['price'], 'sizes': p['sizes'], 'k': p.get('_k')}, ensure_ascii=False)};
    window.REVIEWS = [];
  </script>
</body>
</html>
'''
