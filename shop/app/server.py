# -*- coding: utf-8 -*-
"""Сервер магазину URBAN. Перед ним стоїть Caddy (фото, стилі, стиснення); тут — сторінки з бази, замовлення, адмінка, фонові завдання."""
import hashlib, hmac, json, os, re, secrets, sys, threading, time, traceback, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core as C, orders as O, render as R
from core import ex, q, now

ADMIN = open(os.path.join(C.HERE, 'admin.html'), encoding='utf-8').read()
P404 = open(os.path.join(R.ROOT, '404.html'), encoding='utf-8').read()
SETUP = open(os.path.join(C.HERE, 'setup.sha256')).read().strip()   # відбиток одноразового коду: діє, лише доки пароль не задано
_hits, _hl = {}, threading.Lock()

def limited(key, n, sec):
    t = time.time()
    with _hl:
        if len(_hits) > 5000: _hits.clear()
        a = [x for x in _hits.get(key, []) if x > t - sec]; a.append(t); _hits[key] = a
        return len(a) > n

def pw_hash(p, salt=None):
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + ':' + hashlib.scrypt(p.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()
def pw_ok(p, s): return hmac.compare_digest(pw_hash(p, bytes.fromhex(s.split(':')[0])), s)
def admin_pw(): r = q("SELECT value FROM settings WHERE key='admin_pw'"); return json.loads(r[0]['value']) if r else None

class H(BaseHTTPRequestHandler):
    protocol_version, server_version, sys_version, timeout = 'HTTP/1.1', 'URBAN', '', 65
    def log_message(self, *a): pass
    def out(self, code, body='', ct='text/html; charset=utf-8', **hd):
        b = body if isinstance(body, bytes) else body.encode()
        if code == 200 and self.command in ('GET', 'HEAD') and 'no-store' not in hd.get('Cache_Control', ''):
            tag = 'W/"' + hashlib.md5(b).hexdigest()[:16] + '"'; hd['ETag'] = tag
            if self.headers.get('If-None-Match') == tag: code, b = 304, b''
        self.send_response(code); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(b)))
        for k, v in hd.items(): self.send_header(k.replace('_', '-'), v)
        if R.PREVIEW: self.send_header('X-Robots-Tag', 'noindex, nofollow')
        self.end_headers()
        if self.command != 'HEAD': self.wfile.write(b)
    def js(self, o, code=200, **hd): self.out(code, json.dumps(o, ensure_ascii=False), 'application/json; charset=utf-8', Cache_Control='no-store', **hd)
    def ip(self): return self.headers.get('X-Real-IP') or (self.headers.get('X-Forwarded-For') or '').split(',')[0].strip() or self.client_address[0]
    def do_HEAD(self): self.do_GET()

    def do_GET(self):
        try:
            u = urllib.parse.urlsplit(self.path); p, qs = u.path, ('?' + u.query if u.query else '')
            if p == '/healthz': return self.js({'ok': True})
            if p == '/': return self.out(200, R.page_home(), Cache_Control='no-cache')
            m = re.fullmatch(r'/products/([a-z0-9-]+)(/?)(index\.html)?', p)
            if m:
                x = C.by_slug(m[1])
                if not x or x['id'] not in R.NIMG: return self.out(404, P404, Cache_Control='no-cache')
                if not m[2] or m[3]: return self.out(308, '', Location=f'/products/{m[1]}/{qs}')
                return self.out(200, R.page_product(x), Cache_Control='no-cache')
            m = re.fullmatch(r'/brands/([a-z0-9-]+)(/?)', p)
            if m and m[1] in R.BR.BRANDS: return self.out(200, R.page_brand(m[1]), Cache_Control='no-cache') if m[2] else self.out(308, '', Location=p + '/' + qs)
            if p == '/assets/products.js': return self.out(200, R.js(), 'text/javascript; charset=utf-8', Cache_Control='public, max-age=31536000, immutable' if 'v=' in u.query else 'no-cache')
            if p == '/sitemap.xml': return self.out(200, R.xml_sitemap(), 'application/xml; charset=utf-8', Cache_Control='no-cache')
            if p == '/feed.xml': return self.out(200, R.xml_feed(), 'application/xml; charset=utf-8', Cache_Control='no-cache')
            if p in ('/admin', '/admin/'): return self.out(200, ADMIN, Cache_Control='no-store', X_Frame_Options='DENY', Referrer_Policy='no-referrer', X_Robots_Tag='noindex')
            if p.startswith('/api/admin/'): return self.admin(p[11:], dict(urllib.parse.parse_qsl(u.query)), None)
            self.out(404, P404, Cache_Control='no-cache')
        except (BrokenPipeError, ConnectionResetError): pass
        except Exception: traceback.print_exc(); self.out(500, 'Помилка. Спробуйте ще раз.', Cache_Control='no-store')

    def do_POST(self):
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if n > 40000: self.close_connection = True; return self.js({'ok': False, 'error': 'Забагато даних'}, 413)
            raw = self.rfile.read(n)
            try: d = json.loads(raw or b'{}'); assert isinstance(d, dict)
            except Exception: return self.js({'ok': False, 'error': 'Невірний запит'}, 400)
            p = urllib.parse.urlsplit(self.path).path
            if p in ('/api/order', '/api/lead'):
                if d.get('website'): return self.js({'ok': True, 'id': 'UG-000000', 'total': 0})   # пастка для ботів
                if limited('o' + self.ip(), 12, 600): return self.js({'ok': False, 'error': 'Забагато спроб. Зачекайте кілька хвилин або зателефонуйте нам.'}, 429)
                try: r = O.create(d) if p == '/api/order' else O.lead(d)
                except O.Bad as b: return self.js({'ok': False, 'code': b.code, 'error': b.msg, **b.extra}, 409 if b.code == 'gone' else 422)
                WAKE.set(); return self.js(r)
            if p.startswith('/api/admin/'): return self.admin(p[11:], {}, d)
            self.js({'ok': False}, 404)
        except (BrokenPipeError, ConnectionResetError): pass
        except Exception: traceback.print_exc(); self.js({'ok': False, 'error': 'Помилка сервера'}, 500)

    # ---------- адмінка ----------
    def authed(self):
        m = re.search(r'(?:^|;\s*)urban_admin=([\w-]+)', self.headers.get('Cookie') or '')
        return bool(m and q('SELECT 1 FROM sessions WHERE token=? AND expires>?', hashlib.sha256(m[1].encode()).hexdigest(), time.time()))
    def login(self):
        t = secrets.token_urlsafe(32)
        ex('DELETE FROM sessions WHERE expires<?', time.time()); ex('INSERT INTO sessions VALUES(?,?)', hashlib.sha256(t.encode()).hexdigest(), time.time() + 30 * 86400)
        sec = '' if os.environ.get('INSECURE_COOKIE') else ' Secure;'
        self.js({'ok': True}, Set_Cookie=f'urban_admin={t}; Path=/; HttpOnly;{sec} SameSite=Strict; Max-Age=2592000')

    def admin(self, a, g, d):
        if d is not None and self.headers.get('X-Admin') != '1': return self.js({'ok': False}, 403)
        if a == 'status': return self.js({'auth': self.authed(), 'setup': admin_pw() is None})
        if a in ('login', 'setup') and d is not None:
            if limited('l' + self.ip(), 8, 900) or limited('lall', 60, 900): return self.js({'ok': False, 'error': 'Забагато спроб. Зачекайте 15 хвилин.'}, 429)
            pw = str(d.get('password') or '')
            if a == 'setup':
                if admin_pw() is not None or not hmac.compare_digest(hashlib.sha256(str(d.get('code') or '').encode()).hexdigest(), SETUP): return self.js({'ok': False, 'error': 'Посилання вже використане або невірне'}, 403)
                if len(pw) < 10: return self.js({'ok': False, 'error': 'Пароль — щонайменше 10 символів'}, 422)
                ex('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO NOTHING', 'admin_pw', json.dumps(pw_hash(pw))); return self.login()
            s = admin_pw()
            if not s or not pw_ok(pw[:200], s): time.sleep(.5); return self.js({'ok': False, 'error': 'Невірний пароль'}, 403)
            return self.login()
        if not self.authed(): return self.js({'ok': False, 'error': 'Увійдіть'}, 401)
        f = getattr(self, ('g_' if d is None else 'p_') + a, None) if re.fullmatch('[a-z]+', a) else None
        return f(g if d is None else d) if f else self.js({'ok': False}, 404)

    def g_state(self, g):
        S = C.settings(); P = C.catalog()
        self.js({'ok': True, 'settings': {k: S[k] for k in C.DEFAULTS if k != 'feeds'}, 'feeds': [{'id': C.feed_id(f['url']), 'name': f['name'], 'total': S.get('feed_totals', {}).get(C.feed_id(f['url']))} for f in S['feeds']],
                 'cats': {k: v[1] for k, v in C.CATS.items()}, 'statuses': C.STATUSES, 'total': len(P), 'visible': sum(not p['hidden'] for p in P),
                 'nofeed': q('SELECT COUNT(*) n FROM products WHERE feed IS NULL')[0]['n'], 'log': q('SELECT * FROM synclog ORDER BY id DESC LIMIT 30'), 'syncing': C.SYNC.locked(),
                 'telegram': all(O.tg()), 'preview': R.PREVIEW, 'stuck': q('SELECT target,error,tries FROM outbox WHERE sent=0 AND tries>2 LIMIT 10'),
                 'new': q("SELECT COUNT(*) n FROM orders WHERE status='Нове'")[0]['n'], 'leads': q('SELECT * FROM leads ORDER BY done, id DESC LIMIT 50')})
    def g_orders(self, g):
        w, a = ['1=1'], []
        if g.get('status') in C.STATUSES: w.append('status=?'); a.append(g['status'])
        s = (g.get('q') or '').strip()
        if s: w.append("(number LIKE ? OR name LIKE ? OR phone LIKE ? OR ttn LIKE ?)"); a += [f'%{s}%'] * 2 + [f"%{re.sub(chr(92) + 'D', '', s) or s}%", f'%{s}%']
        r = q(f"SELECT * FROM orders WHERE {' AND '.join(w)} ORDER BY id DESC LIMIT 100", *a)
        for o in r: o['items'] = q('SELECT * FROM order_items WHERE order_id=?', o['id']); o.pop('client_key')
        self.js({'ok': True, 'orders': r})
    def p_order(self, d):
        if d.get('status') and d['status'] not in C.STATUSES: return self.js({'ok': False, 'error': 'Невідомий статус'}, 422)
        for k, n in (('status', 40), ('ttn', 40), ('note', 1000)):
            if k in d: ex(f'UPDATE orders SET {k}=?, updated=? WHERE id=?', str(d[k] or '')[:n], now(), int(d['id']))
        self.js({'ok': True})
    def p_lead(self, d): ex('UPDATE leads SET done=? WHERE id=?', int(bool(d.get('done'))), int(d['id'])); self.js({'ok': True})
    def g_products(self, g):
        s, f, cat, S = (g.get('q') or '').lower().split(), g.get('f'), g.get('cat'), C.settings()
        r = [p for p in C.catalog() if (not cat or p['cat'] == cat) and all(w in f"{p['name']} {p['art']} {p['sku']} {p['id']} {p['supplier']}".lower() for w in s)
             and {'visible': not p['hidden'], 'hidden': bool(p['hidden']), 'manual': bool(p['manual_price'] or p['manual_state'] or p['manual_name'])}.get(f, True)]
        o = max(0, int(g.get('o') or 0))
        self.js({'ok': True, 'n': len(r), 'items': [{**{k: p.get(k) for k in ('id', 'slug', 'name', 'art', 'sku', 'price', 'drop', 'sizes', 'hidden', 'supplier', 'manual_price', 'manual_state', 'manual_name', 'cat')},
                 'image': R.img(p), 'pinned': p['sku'] in S['pinned'], 'hero': p['slug'] in S['hero']} for p in r[o:o + 40]]})
    def p_product(self, d):
        i = int(d['id']); p = next((x for x in C.catalog() if x['id'] == i), None)
        if not p: return self.js({'ok': False}, 404)
        if 'price' in d:
            v = int(d['price']) if d['price'] else None
            if v is not None and not 1 <= v <= 100000: return self.js({'ok': False, 'error': 'Невірна ціна'}, 422)
            if v and p['drop'] and v < p['drop'] and not d.get('sure'): return self.js({'ok': False, 'confirm': f"Ціна {v} грн нижча за закупівельну ({int(p['drop'])} грн). Це збиток. Зберегти?"}, 409)
            ex('UPDATE products SET manual_price=? WHERE id=?', v, i)
        if 'state' in d: ex('UPDATE products SET manual_state=? WHERE id=?', d['state'] if d['state'] in ('hide', 'show') else None, i)
        if 'name' in d: ex('UPDATE products SET manual_name=? WHERE id=?', str(d['name'] or '').strip()[:160] or None, i)
        S = C.settings()
        if 'pinned' in d: C.set_setting('pinned', ([p['sku']] if d['pinned'] else []) + [x for x in S['pinned'] if x != p['sku']])
        if 'hero' in d: C.set_setting('hero', (([p['slug']] if d['hero'] else []) + [x for x in S['hero'] if x != p['slug']])[:4])
        C.bump(); self.js({'ok': True})
    def p_settings(self, d):
        rng = {'markup': (0, 10000), 'min_sizes': (1, 10), 'prepay': (0, 1000)}
        for k, v in d.items():
            if k in rng:
                try: v = int(v); assert rng[k][0] <= v <= rng[k][1]
                except Exception: return self.js({'ok': False, 'error': f'Число має бути від {rng[k][0]} до {rng[k][1]}'}, 422)
            elif k in ('hero_kicker', 'hero_title1', 'hero_title2', 'hero_cta'): v = str(v).strip()[:60]
            elif k == 'pay_jar':
                v = str(v).strip()
                if v and not re.fullmatch(r'https://send\.monobank\.ua/jar/[\w]+', v): return self.js({'ok': False, 'error': 'Посилання на банку виглядає так: https://send.monobank.ua/jar/…'}, 422)
            else: return self.js({'ok': False}, 422)
            C.set_setting(k, v)
        self.js({'ok': True})
    def p_feed(self, d):
        F = C.settings()['feeds']
        if d.get('remove'):
            C.set_setting('feeds', [f for f in F if C.feed_id(f['url']) != d['remove']]); ex('UPDATE products SET feed=NULL WHERE feed=?', d['remove']); return self.js({'ok': True})
        u, n = str(d.get('url') or '').strip(), str(d.get('name') or '').strip()[:60]
        if not C.check_feed_url(u) or '/export/' not in u: return self.js({'ok': False, 'error': 'Потрібне посилання експорту з кабінету MyDrop'}, 422)
        if 'price_field=drop_price' not in u: return self.js({'ok': False, 'error': 'У вигрузці має бути «Дроп. ціна», а не «Ціна продажу»'}, 422)
        if any(f['url'] == u for f in F): return self.js({'ok': False, 'error': 'Це посилання вже додано'}, 422)
        C.set_setting('feeds', F + [{'url': u, 'name': n or f'Вигрузка {len(F) + 1}'}]); threading.Thread(target=C.sync_all, daemon=True).start(); self.js({'ok': True})
    def p_sync(self, d): threading.Thread(target=C.sync_all, daemon=True).start(); self.js({'ok': True})
    def p_logout(self, d): ex('DELETE FROM sessions'); self.js({'ok': True}, Set_Cookie='urban_admin=; Path=/; Max-Age=0')

WAKE = threading.Event()
def worker():
    while True:
        try: O.flush()
        except Exception: traceback.print_exc()
        WAKE.wait(20); WAKE.clear()
def syncer():
    time.sleep(5)
    while True:
        try: C.sync_all(); C.backup()
        except Exception: traceback.print_exc()
        time.sleep(3600)

if __name__ == '__main__':
    C.load_order(); print('нових товарів:', C.seed(), 'усього:', len(C.catalog()), 'режим:', 'перегляд' if R.PREVIEW else 'робочий', flush=True)
    for f in (worker, syncer) if not os.environ.get('NO_JOBS') else (worker,): threading.Thread(target=f, daemon=True).start()
    s = ThreadingHTTPServer(('127.0.0.1', int(os.environ.get('APP_PORT', 9000))), H); s.daemon_threads = True; s.serve_forever()
