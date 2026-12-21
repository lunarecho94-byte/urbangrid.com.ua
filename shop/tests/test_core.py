# -*- coding: utf-8 -*-
"""python3 shop/tests/test_core.py — новий каталог має точно збігатися зі старим; вигрузки, запобіжники, повторний імпорт."""
import os, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DB_PATH'] = os.path.join(tempfile.mkdtemp(), 't.sqlite3'); os.environ['SEED_DIR'] = os.path.join(R, 'tools/data')
sys.path.insert(0, os.path.join(R, 'tools')); from catalog import P as OLD, CATS as OC
for m in ('brands', 'categorize'): sys.modules.pop(m, None)
sys.path.insert(0, os.path.join(R, 'shop/app')); import core as C
C.load_order(); assert C.seed() == len(OLD); assert C.seed() == 0
N = C.catalog(); assert [p['id'] for p in N] == [p['id'] for p in OLD], 'порядок'
assert list(OC) == list(C.CATS) and all(OC[k] == C.CATS[k] for k in OC), 'категорії'
for a, b in zip(N, OLD):
    for k in ('slug', 'sku', 'art', 'name', 'cat', 'badge', 'hidden', 'sizes') + (() if b['hidden'] else ('price',)): assert a[k] == b[k], (a['id'], k, a[k], b[k])
print('каталог збігається:', len(N), 'видимих', sum(not p['hidden'] for p in N))
def yml(items, close=True):
    s = '<yml_catalog><shop><offers>' + ''.join(f'<offer id="{i}s{n}" available="{"true" if q else "false"}" group_id="{i}"><name>x</name><price>{d}</price><quantity_in_stock>{q}</quantity_in_stock><param name="Размер" unit="">{s}</param></offer>' for i, d, sz in items for n, (s, q) in enumerate(sz)) + '</offers></shop>' + ('</yml_catalog>' if close else '')
    s = s.encode(); return [s[i:i + 37] for i in range(0, len(s), 37)]
vis = [p for p in N if not p['hidden'] and p['supplier'] == 'OWN'][:10]; ids = {p['id'] for p in N}
rows, tot, ok = C.parse_yml(yml([(p['id'], 700, [('S', 1), ('М', 2), ('XXL', 3), ('L (брак)', 5), ('XL', 0)]) for p in vis] + [(999, 1, [('S', 1)])]), ids)
assert ok and tot == 11 and len(rows) == 10 and rows[vis[0]['id']]['sizes'] == [('S', 1), ('M', 2), ('2XL', 3)], rows
assert C.apply_stock(rows, 't', 'f1') == 10 and C.apply_stock(rows, 't', 'f1') == 0
p = C.by_slug(vis[0]['slug']); assert p['price'] == 1200 and p['sizes'] == ['S', 'M', '2XL'] and not p['hidden']
try: C.apply_stock({i: {'drop': None, 'sizes': [], 'in_stock': False} for i in rows}, 't'); assert 0
except C.Suspicious: pass
assert not C.by_slug(vis[0]['slug'])['hidden']
i = vis[0]['id']; C.apply_stock({i: {'drop': None, 'sizes': [], 'in_stock': False}}, 't'); assert C.by_slug(vis[0]['slug'])['hidden']
C.ex('UPDATE products SET manual_price=999 WHERE id=?', vis[1]['id']); C.bump(); C.seed(); assert C.by_slug(vis[1]['slug'])['price'] == 999
assert not C.parse_yml(yml([(1, 1, [('S', 1)])], False), ids)[2]
assert not C.check_feed_url('http://localhost/x') and not C.check_feed_url('https://evil.com/?mydrop.com.ua') and C.check_feed_url('https://backend.mydrop.com.ua/a')
print('OK')
