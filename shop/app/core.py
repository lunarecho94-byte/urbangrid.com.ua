# -*- coding: utf-8 -*-
"""Серце магазину URBAN: база SQLite, правила ціни й наявності, імпорт товарів і вигрузок постачальників.

Принципи (завдання власника 21.12.2026):
  • ключ товару — номер у MyDrop, ключ варіанта — товар + розмір; повторний імпорт оновлює, а не дублює;
  • товар, що зник із вигрузки, не видаляється — «немає в наявності», сторінка лишається;
  • перед застосуванням вигрузки порівнюємо кількість позицій із попередньою — різке падіння не застосовуємо;
  • ціна = закупівля + націнка (settings.markup), власна ціна з адмінки має перевагу.
"""
import datetime, json, os, re, sqlite3, threading, time, urllib.error, urllib.parse, urllib.request, zlib
import brands as BR
from categorize import guess

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = os.environ.get('SEED_DIR') or os.path.join(HERE, 'seed')
DB = os.environ.get('DB_PATH') or os.path.join(HERE, '..', 'data', 'shop.sqlite3')
STOCK_URL = os.environ.get('STOCK_URL', 'https://raw.githubusercontent.com/lunarecho94-byte/urbangrid.com.ua/main/tools/data/stock.json')

CATS = {
    'men-jackets': ('Чоловічі зимові куртки', 'Чоловічі куртки'), 'leather': ('Шкіряні куртки та дублянки', 'Шкіра й дублянки'),
    'women': ('Жіночий одяг', 'Жінкам'), 'vests': ('Чоловічі жилети', 'Жилети'), 'knit': ('Костюми та комплекти', 'Костюми'),
    'sweaters': ('Светри, джемпери та кофти', 'Светри й кофти'), 'pants': ('Утеплені джинси та брюки', 'Утеплені штани'),
    'hoodies': ('Худі та світшоти на флісі', 'Худі й світшоти'), 'acc': ('Аксесуари', 'Аксесуари'),
}
STATUSES = ['Нове', 'Підтверджено', 'Доставку оплачено', 'Відправлено', 'Виконано', 'Скасовано']

SCHEMA = '''
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, supplier TEXT, base TEXT NOT NULL,
  drop_price REAL, in_stock INTEGER, feed TEXT, manual_price INTEGER, manual_state TEXT, manual_name TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS variants(product_id INTEGER NOT NULL, size TEXT NOT NULL, pos INTEGER, qty INTEGER, PRIMARY KEY(product_id, size));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders(
  id INTEGER PRIMARY KEY AUTOINCREMENT, number TEXT UNIQUE NOT NULL, client_key TEXT UNIQUE, kind TEXT, status TEXT NOT NULL,
  name TEXT, phone TEXT, city TEXT, warehouse TEXT, comment TEXT, no_call INTEGER, utm TEXT, page TEXT, total INTEGER, prepay INTEGER,
  ttn TEXT, note TEXT, test INTEGER DEFAULT 0, created TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS order_items(order_id INTEGER NOT NULL, product_id INTEGER, slug TEXT, name TEXT, art TEXT, sku TEXT, size TEXT, qty INTEGER, price INTEGER, drop_price REAL);
CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, name TEXT, phone TEXT, city TEXT, text TEXT, product TEXT, done INTEGER DEFAULT 0, created TEXT);
CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY AUTOINCREMENT, target TEXT, payload TEXT, tries INTEGER DEFAULT 0, next REAL, sent INTEGER DEFAULT 0, error TEXT);
CREATE TABLE IF NOT EXISTS synclog(id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, source TEXT, ok INTEGER, message TEXT);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, expires REAL);
'''

LOCK = threading.RLock()
_db = None

def now():
    from zoneinfo import ZoneInfo
    return datetime.datetime.now(ZoneInfo('Europe/Kyiv')).strftime('%Y-%m-%d %H:%M:%S')

def db():
    global _db
    if _db is None:
        os.makedirs(os.path.dirname(os.path.abspath(DB)), exist_ok=True)
        _db = sqlite3.connect(DB, check_same_thread=False)
        _db.row_factory = sqlite3.Row
        _db.execute('PRAGMA journal_mode=WAL'); _db.execute('PRAGMA synchronous=NORMAL'); _db.execute('PRAGMA busy_timeout=5000')
        _db.executescript(SCHEMA)
    return _db

def q(sql, *a):
    with LOCK: return [dict(r) for r in db().execute(sql, a)]

def ex(sql, *a):
    with LOCK, db(): return db().execute(sql, a)

# ---------- налаштування ----------
DEFAULTS = {'markup': 500, 'min_sizes': 3, 'prepay': 150, 'pay_jar': '', 'pinned': [], 'hero': [], 'cat_banners': {},
            'hero_kicker': 'Зимова колекція', 'hero_title1': 'Тепло', 'hero_title2': 'для міста', 'hero_cta': 'Перейти', 'feeds': []}

def settings():
    s = dict(DEFAULTS); s.update({r['key']: json.loads(r['value']) for r in q('SELECT * FROM settings')}); return s

def set_setting(k, v):
    ex('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', k, json.dumps(v, ensure_ascii=False)); bump()

# ---------- номер версії каталогу: змінюється з кожною зміною, від нього залежить кеш сторінок ----------
_rev = [int(time.time())]
def rev(): return _rev[0]
def bump(): _rev[0] = max(_rev[0] + 1, int(time.time())); _cat.clear()

# ---------- розміри ----------
SIZE_JUNK_ROW = re.compile(r'брак|уцін|нюанс|sempl|семпл', re.I)
ONE = re.compile(r'^(сірий|червоний|чорний|білий|синій|бежевий|зелений|рожевий|кепка|шапка)$|standa?rt|one ?size|універсал|универсал', re.I)
SIZE_JUNK = re.compile(r'\(.*?\)|нюанс|уцінк|брак|мін\b', re.I)
def clean_size(s):
    s = re.sub(r'\s+', ' ', SIZE_JUNK.sub('', s or '')).strip(' -,;')
    if not s: return s
    if re.fullmatch(r'(?i)standa?r[dt]|one\s*size|універсальн\S*|єдиний', s): return 'Універсальний'
    n = norm_size(s)
    if n and re.fullmatch(r'\d{2,3}-\d{2,3}', n): n = n.replace('-', '–')
    return n if n else re.sub(r'\s*[-–]\s*', '–', s).replace('М', 'M').replace('С', 'S')
SIZE_RX = re.compile(r'^(\d{0,1}X{0,4}[SML]|\d{2,3}(-\d{2,3})?|[SML]-\d?X{0,3}[SML]|\d?X{1,4}L-\d?X{1,4}L|ONE ?SIZE|ЄДИНИЙ)$')
CYR = str.maketrans({'С': 'S', 'М': 'M', 'Л': 'L', 'Х': 'X', 'Ь': '', 'с': 'S', 'м': 'M', 'л': 'L', 'х': 'X'})
def norm_size(s):
    u = s.upper().replace(' ', '').translate(CYR)
    u = {'XXL': '2XL', 'XXXL': '3XL', 'XXXXL': '4XL'}.get(u, u)
    return u if SIZE_RX.match(u) else None

def parse_size(s):
    """Назва розміру постачальника → розмір на сайті; None — такий не продаємо (брак, уцінка)."""
    s = (s or '').strip()
    if not s: return 'Універсальний'
    if SIZE_JUNK_ROW.search(s): return None
    if ONE.search(s): return 'Універсальний'
    c = clean_size(re.sub(r'\s*\(.*?\)', '', s))
    if re.match(r'^[SMLX]+ \d+$', c, re.I): c = c.split()[0]
    return norm_size(c) or c or None

# ---------- товари ----------
def seed():
    """Товари з репозиторію: нові додаються, наявні оновлюють лише опис. Ручні зміни, ціни й залишки з бази не затираються."""
    J = lambda n, d: json.load(open(os.path.join(SEED, n), encoding='utf-8')) if os.path.exists(os.path.join(SEED, n)) else d
    prods, stock, over = J('imported.json', {'products': []})['products'], J('stock.json', {'items': {}})['items'], J('overrides.json', {'items': {}})['items']
    n = 0
    with LOCK, db() as c:
        have = {r[0] for r in c.execute('SELECT id FROM products')}
        for p in prods:
            b = json.dumps(p, ensure_ascii=False)
            if p['id'] in have:
                c.execute('UPDATE products SET base=?, supplier=? WHERE id=? AND base<>?', (b, p.get('supplier'), p['id'], b)); continue
            s, o = stock.get(str(p['id'])), over.get(str(p['id']), {})
            c.execute('INSERT INTO products(id,slug,supplier,base,drop_price,in_stock,manual_price,manual_state,updated) VALUES(?,?,?,?,?,?,?,?,?)',
                      (p['id'], p['slug'], p.get('supplier'), b, s['drop'] if s else None, None if not s else int(s['in_stock']), o.get('price'),
                       'hide' if o.get('hidden') else 'show' if o.get('force_show') else None, now()))
            _variants(c, p['id'], [(x, None) for x in ((s or {}).get('sizes') or p.get('sizes') or [])]); n += 1
        if not c.execute('SELECT 1 FROM settings LIMIT 1').fetchone():
            st = J('settings.json', {})
            for k in DEFAULTS:
                if k in st: c.execute('INSERT INTO settings VALUES(?,?)', (k, json.dumps(st[k], ensure_ascii=False)))
    bump(); return n

def _variants(c, pid, sizes):
    c.execute('DELETE FROM variants WHERE product_id=?', (pid,))
    c.executemany('INSERT OR IGNORE INTO variants VALUES(?,?,?,?)', [(pid, s, i, n) for i, (s, n) in enumerate(sizes)])

_KIDS = re.compile(r'дитяч|дитин|для дівчинки|для хлопчика|дівчинк|хлопчик|підліт|малюк|шкільн|\bkids\b|\bbaby\b|junior', re.I)
_ONE = {'УНІВЕРСАЛЬНИЙ', 'ONE SIZE', 'ONESIZE', 'ЄДИНИЙ'}
def _age(s):
    m = re.match(r'^(\d{1,2})\s*[-–]\s*(\d{1,2})$', str(s).strip()); return bool(m) and int(m.group(1)) <= 16

_cat = {}
def catalog():
    """Усі товари з остаточною ціною, розмірами, категорією й причиною, чому схований (hidden). Те саме правило, що й на старому сайті."""
    with LOCK:
        if 'P' in _cat: return _cat['P']
        S = settings(); sizes = {}
        for r in q('SELECT * FROM variants ORDER BY product_id, pos'): sizes.setdefault(r['product_id'], []).append(r['size'])
        proofs = {}
        f = os.path.join(SEED, 'brand_proofs.json')
        if os.path.exists(f): proofs = {x['mydrop_id']: x for x in json.load(open(f, encoding='utf-8'))['proofs']}
        P = []
        for r in q('SELECT * FROM products'):
            p = json.loads(r['base']); p.setdefault('brand', None); p.setdefault('origin', None)
            p['sizes'] = sizes.get(p['id'], []) or p.get('sizes') or []
            p['drop'] = r['drop_price']; p['hidden'] = None
            if r['in_stock'] == 0: p['hidden'] = 'немає в наявності у постачальника'
            elif r['drop_price']: p['price'] = int(round(r['drop_price'])) + int(S['markup'])
            if not p['hidden'] and p.get('cat') != 'acc' and not all(str(x).upper() in _ONE for x in p['sizes']) and len(p['sizes']) < int(S['min_sizes']):
                p['hidden'] = f"менше {S['min_sizes']} розмірів у наявності"
            if r['manual_price']: p['price'] = r['manual_price']
            if r['manual_state'] == 'show' and r['in_stock'] != 0: p['hidden'] = None
            if r['manual_state'] == 'hide': p['hidden'] = 'сховано вручну'
            if p['brand'] and not (proofs.get(p['id']) and proofs[p['id']].get('brand') == p['brand']): p['hidden'] = 'бренд без чинного підтвердження оригінальності'
            if _KIDS.search(p.get('name', '')) or (p['sizes'] and sum(map(_age, p['sizes'])) >= max(1, len(p['sizes']) / 2)): p['hidden'] = 'дитячий товар — на сайті не продаємо'
            p['manual_price'], p['manual_state'], p['manual_name'] = r['manual_price'], r['manual_state'], r['manual_name']
            P.append(p)
        P.sort(key=lambda p: _ORDER.get(p['id'], 1e9))
        P.sort(key=lambda p: p.get('added') or ((p.get('imported') or '') + 'T00:00:00'), reverse=True)
        pin = [str(x).upper() for x in S['pinned']]
        P.sort(key=lambda p: pin.index(str(p.get('sku', '')).upper()) if str(p.get('sku', '')).upper() in pin else len(pin))
        cnt = {}
        for p in P: k = str(p.get('sku') or '').strip().lower(); cnt[k] = cnt.get(k, 0) + 1
        for p in P:
            s = str(p.get('sku') or '').strip(); p['vsku'] = s
            if not s: p['sku'] = str(p['id'])
            elif cnt[s.lower()] > 1 and s != str(p['id']): p['sku'] = f"{s}-{p['id']}"
            p['art'] = s or str(p['id'])
            p['name'] = re.sub(r'^\s*\(\s*[пП]\s*\)\s*', '', p.get('name', '')).strip()
            g = guess(p['name'])
            if g and g != p.get('cat') and not (p.get('cat') == 'women' and g != 'women' and not re.search(r'чоловіч|мужск|чол\b', p['name'], re.I)): p['cat'] = g
            if p.get('cat') != 'acc' and 'Аксесуар' in str(p.get('badge', '')):
                t = p['name'] + ' ' + str(p.get('material', ''))
                p['badge'] = '🔥 На флісі' if re.search(r'фліс|флис', t, re.I) else ('❄️ Зима' if re.search(r'утепл|зим|пух|хутр|синтепон', t, re.I) else '🆕 Новинка')
            if p['manual_name']: p['name'] = p['manual_name']
        _cat['P'] = P; _cat['slug'] = {p['slug']: p for p in P}
        return P

_ORDER = {}
def load_order():
    f = os.path.join(SEED, 'imported.json')
    if os.path.exists(f): _ORDER.update({p['id']: i for i, p in enumerate(json.load(open(f, encoding='utf-8'))['products'])})

def by_slug(s): catalog(); return _cat['slug'].get(s)

# ---------- залишки ----------
class Suspicious(Exception): pass

def log(source, ok, msg):
    ex('INSERT INTO synclog(at,source,ok,message) VALUES(?,?,?,?)', now(), source, int(ok), msg)
    ex('DELETE FROM synclog WHERE id < (SELECT MAX(id) FROM synclog) - 500')
    print(f'[sync] {source}: {msg}', flush=True)

def apply_stock(rows, source, feed=None):
    """rows: {id: {'drop':…, 'sizes':[(розмір, к-сть)], 'in_stock':bool}}. Повертає кількість змінених товарів.
    Якщо товарів у наявності стало б менше половини (або «зник» увесь постачальник) — нічого не змінюємо."""
    with LOCK, db() as c:
        cur = {r['id']: dict(r) for r in c.execute('SELECT id,supplier,drop_price,in_stock FROM products')}
        rows = {i: v for i, v in rows.items() if i in cur}
        before = [i for i in rows if cur[i]['in_stock']]; after = [i for i in before if rows[i]['in_stock']]
        if len(before) >= 5 and len(after) < len(before) * .5:
            raise Suspicious(f'було в наявності {len(before)}, стало б {len(after)} — не застосовано')
        sup = {}
        for i in before: s = sup.setdefault(cur[i]['supplier'], [0, 0]); s[0] += 1; s[1] += not rows[i]['in_stock']
        bad = {k for k, (n, g) in sup.items() if n >= 5 and g >= .8 * n}
        sz = {}
        for r in c.execute('SELECT product_id,size,qty FROM variants ORDER BY pos'): sz.setdefault(r[0], []).append((r[1], r[2]))
        n = 0
        for i, v in rows.items():
            if cur[i]['supplier'] in bad: continue
            drop = v['drop'] if v['drop'] else cur[i]['drop_price']
            same = bool(cur[i]['in_stock']) == v['in_stock'] and cur[i]['in_stock'] is not None and drop == cur[i]['drop_price'] and (not v['in_stock'] or [s for s, _ in v['sizes']] == [s for s, _ in sz.get(i, [])])
            if not same: n += 1; c.execute('UPDATE products SET drop_price=?, in_stock=?, updated=? WHERE id=?', (drop, int(v['in_stock']), now(), i))
            if v['in_stock'] and (not same or v['sizes'] != sz.get(i)): _variants(c, i, v['sizes'])
            if feed: c.execute('UPDATE products SET feed=? WHERE id=? AND feed IS NOT ?', (feed, i, feed))
    if n: bump()
    if bad: log(source, 0, 'Підозріло: зникли майже всі товари — не застосовано для: ' + ', '.join(map(str, bad)))
    return n

def _get(url, timeout=120):
    r = urllib.request.Request(url, headers={'User-Agent': 'URBAN-shop/1.0', 'Accept-Encoding': 'gzip', 'Cache-Control': 'no-cache'})
    return urllib.request.urlopen(r, timeout=timeout)

def _stream(resp):
    d = zlib.decompressobj(31) if (resp.headers.get('Content-Encoding') or '') == 'gzip' else None
    while True:
        b = resp.read(1 << 18)
        if not b: break
        yield d.decompress(b) if d else b

_OFF = re.compile(rb'<offer\b([^>]*)>(.*?)</offer>', re.S)
def parse_yml(chunks, ids):
    """Потокове читання вигрузки MyDrop (буває 77 МБ): у памʼяті лише один шматок. group_id = номер товару, розмір — у param."""
    out, buf, groups, closed = {}, b'', set(), False
    for ch in chunks:
        buf += ch; end = 0
        for m in _OFF.finditer(buf):
            end = m.end(); h = m.group(1)
            g = re.search(rb'group_id="(\d+)', h) or re.search(rb'\bid="(\d+)', h)
            if not g: continue
            i = int(g.group(1)); groups.add(i)
            if i not in ids: continue
            b = m.group(2); o = out.setdefault(i, {'drop': None, 'sizes': [], 'in_stock': False})
            pr = re.search(rb'<price>\s*([\d.]+)', b)
            if pr: o['drop'] = max(o['drop'] or 0, float(pr.group(1)))
            sz = re.search(r'<param name="(?:Размер|Розмір)"[^>]*>(.*?)</param>'.encode(), b, re.S)
            qt = re.search(rb'<quantity_in_stock>\s*(\d+)', b); qty = int(qt.group(1)) if qt else None
            if b'available="true"' in h and qty != 0:
                s = parse_size(html_unescape(sz.group(1).decode('utf-8', 'replace')) if sz else '')
                if s and s not in [x for x, _ in o['sizes']]: o['sizes'].append((s, qty))
        if b'</yml_catalog>' in buf[-200:]: closed = True
        buf = buf[end:]
        if len(buf) > 8 << 20: buf = buf[-(1 << 20):]
    for o in out.values(): o['in_stock'] = bool(o['sizes'])
    return out, len(groups), closed

from html import unescape as html_unescape

def feed_id(url):
    """Коротка мітка вигрузки без ключа (щоб ключ не потрапляв у журнал)."""
    import hashlib; return hashlib.sha256(url.encode()).hexdigest()[:10]

FEED_HOSTS = {'backend.mydrop.com.ua', 'mydrop.com.ua'}
def check_feed_url(u):
    p = urllib.parse.urlparse(u)
    return p.scheme == 'https' and p.hostname in FEED_HOSTS

def sync_feed(f):
    url, name, fid = f['url'], f.get('name') or 'Вигрузка', feed_id(f['url'])
    try:
        if not check_feed_url(url): raise ValueError('дозволені лише посилання mydrop.com.ua')
        known = {r['id'] for r in q('SELECT id FROM products')}
        u = url + ('&' if '?' in url else '?') + '_=' + str(int(time.time()))   # проти кешу
        with _get(u, 300) as r: rows, total, closed = parse_yml(_stream(r), known)
        if not closed: raise Suspicious('вигрузка обірвалась на півдорозі — не застосовано')
        prev = settings().get('feed_totals', {}).get(fid)
        if not total or (prev and total < prev * .5): raise Suspicious(f'позицій {total}, минулого разу {prev} — не застосовано')
        # те, що раніше приходило з цієї вигрузки, а тепер зникло — «немає в наявності» (не видаляємо)
        for r in q('SELECT id FROM products WHERE feed=?', fid):
            rows.setdefault(r['id'], {'drop': None, 'sizes': [], 'in_stock': False})
        n = apply_stock(rows, name, fid)
        t = settings().get('feed_totals', {}); t[fid] = total
        ex('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', 'feed_totals', json.dumps(t))
        log(name, 1, f'позицій {total}, наших {len(rows)}, змінилось {n}'); return True
    except Exception as e:
        msg = str(e) if isinstance(e, (Suspicious, ValueError)) else f'{type(e).__name__}: {str(e)[:120]}'
        log(name, 0, re.sub(r'(api_key=)[^&\s]+', r'\1…', msg)); return False

_etag = [None]
def sync_git():
    """Запасний шлях, доки посилання вигрузок не додано: свіжий stock.json зі старого сайту. Товари, що вже мають вигрузку, не чіпає."""
    try:
        req = urllib.request.Request(STOCK_URL, headers={'User-Agent': 'URBAN-shop/1.0', **({'If-None-Match': _etag[0]} if _etag[0] else {})})
        try: r = urllib.request.urlopen(req, timeout=60)
        except urllib.error.HTTPError as e:
            if e.code == 304: return True
            raise
        with r: items = json.loads(r.read())['items']; tag = r.headers.get('ETag')
        own = {r['id'] for r in q('SELECT id FROM products WHERE feed IS NOT NULL')}
        rows = {int(i): {'drop': v['drop'], 'sizes': [(s, None) for s in v['sizes']], 'in_stock': v['in_stock']} for i, v in items.items() if i.isdigit() and int(i) not in own}
        n = apply_stock(rows, 'Старий сайт'); _etag[0] = tag
        if n: log('Старий сайт', 1, f'змінилось {n}')
        return True
    except Exception as e:
        log('Старий сайт', 0, str(e)[:160]); return False

SYNC = threading.Lock()
def sync_all():
    if not SYNC.acquire(blocking=False): return False
    try:
        for f in settings()['feeds']: sync_feed(f)
        if q('SELECT 1 FROM products WHERE feed IS NULL LIMIT 1'): sync_git()
        return True
    finally: SYNC.release()

def backup():
    """Копія бази раз на добу поруч із нею, зберігаємо 5 останніх."""
    d = os.path.join(os.path.dirname(os.path.abspath(DB)), 'backup'); os.makedirs(d, exist_ok=True)
    f = os.path.join(d, f'shop-{now()[:10]}.sqlite3')
    if not os.path.exists(f):
        dst = sqlite3.connect(f + '.tmp')
        with LOCK: db().backup(dst)
        dst.close(); os.replace(f + '.tmp', f)
    for x in sorted(y for y in os.listdir(d) if y.endswith('.sqlite3'))[:-5]: os.remove(os.path.join(d, x))
