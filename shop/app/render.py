# -*- coding: utf-8 -*-
"""Сторінки магазину з бази: головна, товар, бренд, products.js, sitemap, фід. Розмітка — та сама, що й на старому сайті."""
import base64, datetime, html, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import core as C, layout, page as PG, sizes as SZ, brands as BR
from core import CATS

ROOT = os.environ.get('SITE_ROOT') or os.path.dirname(os.path.dirname(HERE))
TPL = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
INDEX = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
VER = re.search(r'hn20261017-v\d+', INDEX).group(0)
PREVIEW = os.environ.get('SITE_MODE', 'preview') != 'live'   # тимчасова адреса: без пікселя й без індексації
NIMG = {}
for f in os.listdir(os.path.join(ROOT, 'assets/img')):
    m = re.match(r'w-(\d+)-(\d+)\.webp$', f)
    if m: NIMG[int(m.group(1))] = max(NIMG.get(int(m.group(1)), 0), int(m.group(2)))
_J = lambda n: json.load(open(os.path.join(C.SEED, n), encoding='utf-8'))
_CHARTS, _SLUGS = _J('size_charts.json')['charts'], _J('mydrop_slugs.json')['slugs']

e = lambda s: html.escape(str(s), quote=True)
fmt = lambda n: f'{n:,}'.replace(',', ' ')
_memo = {}
def memo(key, fn):
    """Готові сторінки тримаємо, доки каталог не змінився."""
    k = (C.rev(), datetime.date.today(), PREVIEW)
    if _memo.get('_k') != k: _memo.clear(); _memo['_k'] = k
    if key not in _memo:
        if len(_memo) > 400: _memo.clear(); _memo['_k'] = k
        _memo[key] = fn()
    return _memo[key]

class _Shown:
    def __iter__(self): return iter([p for p in C.catalog() if not p['hidden'] and p['id'] in NIMG])
    def __len__(self): return len(list(iter(self)))
SHOWN = _Shown()

def img(p, n=1):
    return f'/assets/img/w-{p["id"]}-{n}.webp'

def short(p):
    return ' • '.join(p['feats'][:2])

def specs(p):
    extra = [['Бренд', BR.name(p['brand'])], ['Походження', 'Оригінал, підтверджено постачальником']] if p.get('brand') and p.get('origin') == 'original' else []
    return extra + [['Артикул', p['art']], ['Категорія', CATS[p['cat']][0]], ['Розміри в наявності', ', '.join(p['sizes'])],
            ['Розмірна сітка', p['fit']], ['Матеріал', p['material']], ['Утеплювач', p['fill']],
            ['Підкладка', p['lining']], ['Сезон', p['season']], ['Країна виробництва', p['made']]]

def faq(p):
    return [['Як підібрати розмір?', f'{e(p["fit"])}. Напишіть нам у Telegram або Viber свій зріст і вагу — підкажемо розмір за кілька хвилин.'],
            ['Чи можна приміряти перед оплатою?', 'Так. Ви оглядаєте та приміряєте річ у відділенні Нової Пошти й оплачуєте лише якщо все підійшло.'],
            ['Що робити, якщо розмір не підійшов?', 'Обміняємо на інший розмір або повернемо гроші протягом 14 днів, якщо річ не була у вжитку та збережено бирки.'],
            ['Скільки йде доставка?', 'Відправляємо в день замовлення або наступного дня. Нова Пошта доставляє за 1–3 дні по всій Україні.'],
            ['Чи відрізняється колір від фото?', 'Ми використовуємо реальні фото, але відтінок може трохи відрізнятися через налаштування екрана.']]

def is_new(p):
    """Позначка «Новинка»: товар додано на сайт за останні 7 днів (поле added / imported)."""
    d = (p.get('added') or p.get('imported') or '')[:10]
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(d)).days <= 7
    except ValueError:
        return False

def seasons(p):
    """Сезон для фільтра каталогу: winter / demi (річ «осінь / зима» потрапляє в обидва)."""
    t = f"{p.get('season') or ''} {p.get('badge') or ''}".lower()
    out = (['winter'] if re.search(r'зим|фліс', t) else []) + (['demi'] if re.search(r'демі|осін|весн', t) else [])
    return out or ['demi']

def src_key(p):
    """Посилання на товар у MyDrop для замовлення в Telegram (закодоване, щоб у коді сайту не читалося відкритим текстом)."""
    import base64
    sl = _SLUGS.get(p.get('supplier') or '')
    if not sl or not str(p.get('id', '')).isdigit():
        return None
    return base64.b64encode(f"https://mydrop.com.ua/{sl}/p/{p['id']}"[::-1].encode()).decode()

def products_js():
    S = C.settings(); _PINSET = {str(x).upper() for x in S['pinned']}
    items = []
    for p in SHOWN:
        items.append({'slug': p['slug'], 'sku': p['sku'], 'name': p['name'], 'short': short(p), 'price': p['price'], 'oldPrice': None,
                      'badge': p['badge'], 'cat': p['cat'], 'sizes': p['sizes'], 'image': img(p), 'image2': img(p, 2) if NIMG.get(p['id'], 1) > 1 else None, 'url': f'/products/{p["slug"]}/',
                      'brand': p.get('brand'), 'brandName': BR.name(p.get('brand')), 'origin': p.get('origin'),
                      'isNew': is_new(p), 'seasons': seasons(p), 'art': p['art'], 'k': src_key(p), 'pinned': str(p['sku']).upper() in _PINSET})
    head = '/* Каталог URBAN: формується з бази магазину */\n'
    cats = {k: v[1] for k, v in CATS.items()}
    _st = S
    head += 'window.URBAN_PAY = ' + json.dumps({'prepay': int(_st.get('prepay', 150)), 'jar': _st.get('pay_jar', '')}, ensure_ascii=False) + ';\n'
    head += 'window.HERO_SLUGS = ' + json.dumps(_st.get('hero', []), ensure_ascii=False) + ';  // фото банера головної (settings.json → hero), не залежать від закріплення\n'
    head += 'window.CAT_BANNERS = ' + json.dumps(_st.get('cat_banners', {}), ensure_ascii=False) + ';  // фото банерів категорій (settings.json → cat_banners), вибрані вручну без чужих логотипів\n'
    head += 'window.BRANDS = ' + json.dumps({k: v[0] for k, v in BR.BRANDS.items()}, ensure_ascii=False) + ';\n'
    # Компактно (19.12.2026, швидкість): без відступів, без порожніх полів і без url — url відновлюється нижче з slug.
    slim = [{k: v for k, v in it.items() if k != 'url' and v not in (None, False, '', [])} for it in items]
    tail = 'window.PRODUCTS.forEach(function(p){p.url=p.url||"/products/"+p.slug+"/";if(p.oldPrice===undefined)p.oldPrice=null;if(!p.sizes)p.sizes=[];});\n'
    return head + 'window.CATEGORIES = ' + json.dumps(cats, ensure_ascii=False, separators=(',', ':')) + ';\nwindow.PRODUCTS = ' + json.dumps(slim, ensure_ascii=False, separators=(',', ':')) + ';\n' + tail

def sitemap():
    urls = ['https://urbangrid.com.ua/'] + [f'https://urbangrid.com.ua/products/{p["slug"]}/' for p in SHOWN] + \
        [f'https://urbangrid.com.ua/brands/{b}/' for b in BR.BRANDS]
    body = ''.join(f'''  <url>
    <loc>{u}</loc>
    <lastmod>{datetime.date.today().isoformat()}</lastmod>
    <changefreq>{'daily' if i == 0 else 'weekly'}</changefreq>
    <priority>{'1.0' if i == 0 else '0.9'}</priority>
  </url>
''' for i, u in enumerate(urls))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + '</urlset>\n'

def feed():
    """XML-фід для каталогу Meta / Google Merchant (формат RSS 2.0 + g:)."""
    items = ''
    for p in SHOWN:
        items += f'''    <item>
      <g:id>{e(p['sku'])}</g:id>
      <g:title>{e(p['name'])}</g:title>
      <g:description>{e(p['name'] + '. ' + p['material'] + '. Утеплювач: ' + p['fill'] + '. Сезон: ' + p['season'] + '. Артикул: ' + p['art'] + '. Розміри: ' + ', '.join(p['sizes']) + '.')}</g:description>
      <g:link>https://urbangrid.com.ua/products/{p['slug']}/</g:link>
      <g:image_link>https://urbangrid.com.ua{img(p)}</g:image_link>
{''.join(f'      <g:additional_image_link>https://urbangrid.com.ua{img(p, i)}</g:additional_image_link>' + chr(10) for i in range(2, NIMG.get(p['id'], 1) + 1))}      <g:availability>in stock</g:availability>
      <g:price>{p['price']}.00 UAH</g:price>
      <g:condition>new</g:condition>
      <g:brand>{e(BR.name(p['brand'])) if p.get('brand') else 'URBAN'}</g:brand>
      <g:mpn>{e(p['art'])}</g:mpn>
      <g:product_type>{e(CATS[p['cat']][0])}</g:product_type>
      <g:google_product_category>1604</g:google_product_category>
      <g:gender>{'female' if p['cat'] == 'women' else 'male'}</g:gender>
      <g:age_group>adult</g:age_group>
      <g:size>{e('/'.join(p['sizes']))}</g:size>
    </item>
'''
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:g="http://base.google.com/ns/1.0">
  <channel>
    <title>URBAN — зимовий одяг</title>
    <link>https://urbangrid.com.ua/</link>
    <description>Каталог зимового одягу URBAN</description>
{items}  </channel>
</rss>
'''

BRAND_ABOUT = {
    'nike': 'Американський спортивний бренд: худі, спортивні костюми, куртки й пуховики для міста та спорту.',
    'adidas': 'Німецький спортивний бренд із фірмовими трьома смужками: костюми, худі, вітрівки.',
    'puma': 'Німецький бренд спортивного та повсякденного одягу.',
    'new-balance': 'Американський бренд, відомий кросівками та спортивним одягом у стилі casual.',
    'the-north-face': 'Американський бренд одягу для активного відпочинку: пуховики, парки, флісові кофти.',
    'columbia': 'Американський бренд одягу для активного відпочинку: куртки, термоодяг, фліс.',
    'tommy-hilfiger': 'Американський бренд у класичному преппі-стилі: светри, худі, куртки.',
    'calvin-klein': 'Американський бренд мінімалістичного одягу: худі, світшоти, джинси.',
    'lacoste': 'Французький бренд із фірмовим крокодилом: поло, светри, спортивні костюми.',
    'hugo-boss': 'Німецький бренд чоловічого одягу: светри, костюми, куртки.',
    'jordan': 'Лінія Nike, присвячена баскетболу: худі, костюми, куртки.',
    'reebok': 'Спортивний бренд: тренувальний і повсякденний одяг.',
    'champion': 'Американський бренд спортивного одягу: худі та світшоти.',
    'ea7': 'Спортивна лінія Emporio Armani: костюми, пуховики, худі.',
}

def brand_page(slug):
    name, _ = BR.BRANDS[slug]; src = home()
    n = sum(1 for p in SHOWN if p.get('brand') == slug)
    s = src
    title = f'{name} — оригінальний одяг {name} в Україні | URBAN'
    s = re.sub(r'<title>.*?</title>', f'<title>{e(title)}</title>', s, count=1, flags=re.S)
    s = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{e(name)} в магазині URBAN: лише оригінальні речі з підтвердженим походженням. Оплата при отриманні, примірка у відділенні Нової Пошти.">\n  <link rel="canonical" href="https://urbangrid.com.ua/brands/{slug}/">', s, count=1)
    note = (f'{n} ' + ('товар' if n % 10 == 1 and n % 100 != 11 else 'товари' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 'товарів') + ' в наявності — оригінал, походження підтверджено постачальником') if n else \
           'Скоро: товари зʼявляться, щойно постачальник підтвердить їхню оригінальність документами'
    hero = f'''<section class="u-bhero"><div class="u-bhero-in">
  <div class="u-bhero-crumbs"><a href="/">Головна</a> / {e(name)}</div>
  <h1>{e(name)}</h1>
  <p>{e(BRAND_ABOUT.get(slug, ''))} У URBAN брендові речі продаються лише з підтвердженим походженням: ми не видаємо копії за оригінал.</p>
  <span class="u-bhero-note">{e(note)}</span>
</div></section>'''
    s = s[:s.index('<!-- ============ ГОЛОВНИЙ БАНЕР')] + hero + '\n\n    ' + s[s.index('<!-- КАТАЛОГ -->'):]
    s = s.replace('<h2 class="u-section-title">Бренди</h2>', '<h2 class="u-section-title">Інші бренди</h2>', 1)
    soon = f'''<section id="brandSoon" class="u-bsoon hidden"><h2>Поки товари {e(name)} на перевірці — подивіться наш одяг</h2><div id="brandSoonGrid" class="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3 sm:gap-6"></div></section>'''
    s = s.replace('<!-- КАТАЛОГ -->', soon + '\n\n    <!-- КАТАЛОГ -->', 1)
    boot = f'''<script>window.URBAN_BRAND = {json.dumps(slug)};
  window.URBAN_BRAND_EMPTY = function (total) {{ var b = document.getElementById('brandSoon'); if (!b || total) return; b.classList.remove('hidden'); document.getElementById('catalog').classList.add('hidden'); if (window.renderProducts) renderProducts(document.getElementById('brandSoonGrid'), {{ brand: 'none', limit: 12 }}); }};</script>
  '''
    s = s.replace('<script src="/assets/products.js', boot + '<script src="/assets/products.js', 1)
    return s

def finish(s):
    """Номер версії каталогу в адресі products.js (щоб нові ціни не чекали кешу) і режим попереднього перегляду."""
    s = s.replace(f'/assets/products.js?v={VER}', f'/assets/products.js?v={VER}-{C.rev()}')
    if PREVIEW:
        s = s.replace('<head>', '<head>\n  <meta name="robots" content="noindex,nofollow">\n  <script>window.fbq = function () {}; window.URBAN_PREVIEW = true;</script>', 1)
        s = re.sub(r'<noscript><img[^>]*facebook\.com/tr[^>]*></noscript>', '', s, flags=re.S)
        s = s.replace('<body', '<body data-preview', 1)
    return s

def nav():
    used = [k for k in CATS if any(p['cat'] == k for p in SHOWN)]
    layout.NAV[:] = [(f'/?cat={k}#catalog', CATS[k][1]) for k in used] + [('/#catalog', 'Усі товари')]

def home():
    nav(); S = C.settings(); s = INDEX
    s = re.sub(r'<header class="u-header.*?</header>', lambda m: layout.header(), s, count=1, flags=re.S)
    s = re.sub(r'<footer class="u-footer">.*?</footer>', lambda m: layout.footer(), s, count=1, flags=re.S)
    s = re.sub(r'(<p class="st-kicker[^>]*>).*?(</p>)', lambda m: m.group(1) + e(S['hero_kicker']) + m.group(2), s, count=1)
    s = re.sub(r'(<h1 class="st-hero-title[^>]*>).*?(</h1>)', lambda m: f"{m.group(1)}{e(S['hero_title1'])}<br><span>{e(S['hero_title2'])}</span>{m.group(2)}", s, count=1)
    s = re.sub(r'(<span class="js-ny-cta">).*?(</span>)', lambda m: m.group(1) + e(S['hero_cta']) + m.group(2), s, count=1)
    return s.replace('Лише за доставку — 150 грн', f"Лише за доставку — {int(S['prepay'])} грн")

OUT_BOX = ('<div class="u-gone"><b>Зараз немає в наявності</b><p>Цю модель розібрали. Подивіться схожі нижче або напишіть нам — підкажемо, коли зʼявиться.</p>'
           '<a href="https://t.me/+380974524435" target="_blank" rel="noopener" class="u-btn-main">Написати в Telegram</a></div>')

def product(p):
    nav(); PG.PREPAY = int(C.settings()['prepay'])
    p = dict(p); p['_k'], p['_chart'], p['_nimg'] = src_key(p), _CHARTS.get(str(p['id'])), NIMG.get(p['id'], 1)
    s = PG.head(TPL, p, VER, img, CATS, short(p)) + PG.body(p, p['_nimg'], img, CATS, specs(p), faq(p), SZ.chart(p))
    s = s.replace('доставку (150 грн)', f'доставку ({PG.PREPAY} грн)')
    if p['hidden']:   # немає в наявності: сторінка лишається, але замовити не можна
        s = re.sub(r'<p class="u-stock">.*?</p>', '', s, count=1, flags=re.S)
        s = re.sub(r'<div id="sizes" class="u-sizes.*?(?=<div class="u-ship">)', lambda m: OUT_BOX, s, count=1, flags=re.S)
        s = re.sub(r'<section id="orderForm".*?</section>', '', s, count=1, flags=re.S)
        s = re.sub(r'<div id="stickyBar".*?</div>\s*<button.*?</button>\s*</div>', '', s, count=1, flags=re.S)
    return s

def page_home(): return memo('/', lambda: finish(home()))
def page_product(p): return memo('p' + p['slug'], lambda: finish(product(p)))
def page_brand(b): return memo('b' + b, lambda: finish(brand_page(b)))
def js(): return memo('js', products_js)
def xml_sitemap(): return memo('sm', sitemap)
def xml_feed(): return memo('fd', feed)
