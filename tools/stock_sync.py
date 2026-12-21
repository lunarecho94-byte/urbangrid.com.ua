# -*- coding: utf-8 -*-
"""Швидка синхронізація залишків і цін товарів сайту з MyDrop (без завантаження файлів).

  python3 tools/stock_sync.py pairs > pairs.json      — список [id товару, id постачальника] для браузера
  у кабінеті MyDrop (вкладка https://backend.mydrop.com.ua/...) виконати URBAN_STOCK(<pairs>) з tools/mydrop_export.js
  → рядки «id:A?:дроп:розмір,розмір,...» зберегти у файл
  python3 tools/stock_sync.py apply stock.txt         — оновлює tools/data/stock.json; друкує, що змінилось;
                                                        код виходу 0 — є зміни, 3 — змін немає.
Далі збірка: python3 tools/build.py hn20261017-vXX (catalog.py сам ховає відсутні та товари з < min_sizes розмірів).
"""
import datetime, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import urban

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = os.path.join(ROOT, 'tools', 'data', 'stock.json')
JUNK = re.compile(r'брак|уцін|нюанс|sempl|семпл', re.I)
ONE = re.compile(r'^(сірий|червоний|чорний|білий|синій|бежевий|зелений|рожевий)$|standa?rt|one ?size|універсал|универсал|^кепка$|^шапка$', re.I)

# Номери постачальників у кабінеті MyDrop (перевірено 22.12.2026) — для товарів, яких немає в mydrop_db.json
VID = {'OWN': 1757, 'R.A drop': 2473, 'AdsDrop': 12019, 'She_dropShop': 13129, 'Friday drop': 18861, 'Ro&Go': 26510,
       'Новорічні светри/PAVLENKO_DROP': 32172, 'Саша Сегеда': 37842, 'Brand4Men': 38512, 'Mirage': 38908, 'General Clothes': 40070,
       'ONE VL': 40600, 'MAFIA DROP': 40873}

def pairs():
    from catalog import P
    db = json.load(open(os.path.join(ROOT, 'tools', 'data', 'mydrop_db.json'), encoding='utf-8'))['items']
    # 22.12.2026: товар із невідомим номером постачальника НЕ запитуємо. Раніше підставлявся номер R.A drop (2473),
    # MyDrop відповідав «не знайдено», і 20.12 так помилково сховало 267 товарів OWN, PAVLENKO, ONE VL, Mirage та ін.
    known = [[p['id'], v] for p in P for v in [db.get(str(p['id']), {}).get('vid') or VID.get(p.get('supplier'))] if v]
    print(f'Пропущено (невідомий постачальник): {len(P) - len(known)}', file=sys.stderr)
    print(json.dumps(known, separators=(',', ':')))

def parse_sizes(sz):
    out = []
    for s in sz.split(','):
        s = s.strip()
        if not s or JUNK.search(s): continue
        if ONE.search(s): s = 'Універсальний'
        else: s = re.sub(r'\s*\(.*?\)', '', s)
        c = urban.clean_size(s)
        if re.match(r'^[SMLX]+ \d+$', c, re.I): c = c.split()[0]
        c = urban.norm_size(c) or c
        if c and c not in out: out.append(c)
    return out

def _whole_vendor_gone(rows, st):
    """Запобіжник: якщо «зникли» одразу всі товари постачальника (≥5) — це збій запиту, а не розпродаж. Такі рядки не застосовуємо."""
    from catalog import P
    sup = {str(p['id']): p.get('supplier') for p in P}
    tot, gone = {}, {}
    for pid, _, _, sz in rows:
        if st['items'].get(pid, {}).get('in_stock'):
            tot[sup.get(pid)] = tot.get(sup.get(pid), 0) + 1
            if sz == 'GONE': gone[sup.get(pid)] = gone.get(sup.get(pid), 0) + 1
    bad = {k for k, n in gone.items() if n >= 5 and n >= 0.8 * tot[k]}
    if bad: print('УВАГА, підозрілий збій, не застосовано для:', ', '.join(map(str, bad)))
    return {pid for pid, _, _, sz in rows if sz == 'GONE' and sup.get(pid) in bad}

def apply(path):
    st = json.load(open(ST, encoding='utf-8'))
    changed = []
    _rows = [(l.split(':', 3) + ['', '', ''])[:4] for l in open(path, encoding='utf-8').read().strip().split('\n') if ':' in l]
    _skip = _whole_vendor_gone(_rows, st)
    for line in open(path, encoding='utf-8').read().strip().split('\n'):
        if ':' not in line: continue
        pid, aw, drop, sz = (line.split(':', 3) + ['', '', ''])[:4]
        if pid in _skip: continue
        new = {'in_stock': False, 'sizes': [], 'drop': None} if sz == 'GONE' else None
        if new is None:
            sizes = parse_sizes(sz)
            new = {'in_stock': bool(sizes), 'sizes': sizes, 'drop': float(drop) if re.match(r'^\d+(\.\d+)?$', drop or '') else None}
        old = st['items'].get(pid)
        if old != new:
            changed.append(pid)
            st['items'][pid] = new
    if changed:
        st['updated'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
        json.dump(st, open(ST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'Змінилось товарів: {len(changed)}')
    sys.exit(0 if changed else 3)

if __name__ == '__main__':
    if sys.argv[1:2] == ['pairs']: pairs()
    elif sys.argv[1:2] == ['apply']: apply(sys.argv[2])
    else: print(__doc__)
