# -*- coding: utf-8 -*-
"""Замовлення й звернення. Ціну, наявність і розмір перевіряє сервер за базою (не вірить браузеру).
Спершу замовлення записується в базу, потім черга (outbox) шле копії в Telegram і Google-таблицю з повторами — замовлення не губиться."""
import html, json, os, random, re, sqlite3, time, urllib.parse, urllib.request
import core as C
from core import db, ex, now, q

LEADS_URL = os.environ.get('LEADS_URL', 'https://script.google.com/macros/s/AKfycbxV8jAtsjSV5_v5c-Ut88A3b4ymgJSWugq5SjGMv-I1SX_I65oECgysxCKZsab6ERq4/exec')
CODES = set('050 066 095 099 075 067 068 096 097 098 077 063 073 093 091 092 094'.split())
OP = {**dict.fromkeys(['67', '68', '96', '97', '98', '77'], 'Київстар'), **dict.fromkeys(['50', '66', '95', '99', '75'], 'Vodafone'), **dict.fromkeys(['63', '73', '93'], 'lifecell')}
h = lambda s: html.escape(str(s if s is not None else ''), quote=True)
money = lambda v: f'{int(v):,}'.replace(',', ' ') + ' ₴'
live = lambda: os.environ.get('SITE_MODE', 'preview') == 'live'
site = lambda: os.environ.get('SITE_URL', 'https://urbangrid.com.ua')
tg = lambda: (os.environ.get('TG_BOT_TOKEN', '').strip(), os.environ.get('TG_CHAT_ID', '').strip())

class Bad(Exception):
    def __init__(self, code, msg, **k): super().__init__(msg); self.code, self.msg, self.extra = code, msg, k

def txt(d, k, n, lo=0, msg=None):
    v = re.sub(r'[\x00-\x08\x0b-\x1f]', '', str(d.get(k) or '')).strip()[:n]
    if len(v) < lo: raise Bad(k, msg or f'Заповніть поле {k}')
    return v

def phone(v):
    d = re.sub(r'\D', '', str(v or ''))
    if len(d) == 10: d = '38' + d
    if len(d) != 12 or not d.startswith('38') or d[2:5] not in CODES: raise Bad('phone', 'Введіть коректний український номер')
    return d

def create(d):
    ck = re.sub(r'[^\w-]', '', str(d.get('key') or ''))[:64] or None
    if ck:
        old = q('SELECT number,total FROM orders WHERE client_key=?', ck)
        if old: return {'ok': True, 'id': old[0]['number'], 'total': old[0]['total'], 'repeat': True}
    name, ph = txt(d, 'name', 80, 3, "Вкажіть імʼя та прізвище"), phone(d.get('phone'))
    city, wh = txt(d, 'city', 120, 2, 'Вкажіть місто'), txt(d, 'warehouse', 200, 1, 'Вкажіть відділення')
    if re.search('поштомат|почтомат', wh, re.I): raise Bad('warehouse', 'Доставка лише у відділення Нової Пошти')
    raw = d.get('items'); lines = []
    if not isinstance(raw, list) or not 0 < len(raw) <= 30: raise Bad('items', 'Кошик порожній')
    for i in raw:
        if not isinstance(i, dict): raise Bad('items', 'Кошик порожній')
        p = C.by_slug(str(i.get('slug') or '')); size = str(i.get('size') or '').strip()
        if not p or p['hidden']: raise Bad('gone', f"«{p['name'] if p else 'Товар'}» щойно закінчився. Приберіть його з кошика", slug=i.get('slug'))
        if not size and len(p['sizes']) == 1: size = p['sizes'][0]
        if size not in p['sizes']: raise Bad('gone', f"«{p['name']}»: розміру {size or '—'} вже немає", slug=p['slug'], size=size)
        try: n = int(i.get('qty') or 1)
        except (TypeError, ValueError): n = 1
        lines.append((p, size, min(max(n, 1), 20)))
    total = sum(p['price'] * n for p, _, n in lines); S = C.settings(); t = now()
    o = {'kind': 'Купити в 1 клік' if d.get('kind') == 'oneclick' else 'Кошик', 'name': name, 'phone': ph, 'city': city, 'warehouse': wh, 'comment': txt(d, 'comment', 500),
         'no_call': int(bool(d.get('no_call'))), 'utm': txt(d, 'utm', 600), 'page': txt(d, 'page', 300), 'total': total, 'prepay': int(S['prepay']), 'test': int(not live())}
    with C.LOCK, db() as c:
        for _ in range(20):
            num = f'UG-{random.randint(100000, 999999)}'
            if not c.execute('SELECT 1 FROM orders WHERE number=?', (num,)).fetchone(): break
        oid = c.execute(f"INSERT INTO orders(number,client_key,status,created,updated,{','.join(o)}) VALUES(?,?,?,?,?,{','.join('?' * len(o))})", (num, ck, C.STATUSES[0], t, t, *o.values())).lastrowid
        c.executemany('INSERT INTO order_items VALUES(?,?,?,?,?,?,?,?,?,?)', [(oid, p['id'], p['slug'], p['name'], p['art'], p['sku'], s, n, p['price'], p['drop']) for p, s, n in lines])
        text = order_text(num, o, lines, S)
        _queue(c, 'telegram', {'text': text})
        lst = '\n'.join(f"• {p['name']}, розмір {s} (арт. {p['art']}) × {n} = {p['price'] * n} грн" for p, s, n in lines)
        _queue(c, 'google', {'text': text, 'page': o['page'], 'fields': {'type': 'Замовлення (1 клік)' if d.get('kind') == 'oneclick' else 'Замовлення (кошик)', 'name': name, 'phone': '+' + ph, 'city': city, 'warehouse': wh,
            'message': lst + f"\nПередоплата за доставку {o['prepay']} грн, товар {total} грн при отриманні ({num})" + ('\nНе телефонувати — відправити без дзвінка' if o['no_call'] else '') + (f"\nКоментар: {o['comment']}" if o['comment'] else ''),
            'product': '; '.join(f"{p['name']} (розмір {s}) × {n}" for p, s, n in lines), 'price': total, 'utm': o['utm']}})
    return {'ok': True, 'id': num, 'total': total}

def order_text(num, o, lines, S):
    n = o['phone']; shown = f'+380 ({n[3:5]}) {n[5:8]}-{n[8:10]}-{n[10:]}'; op = OP.get(n[3:5])
    import render as R
    def src(p):
        k = R.src_key(p)
        if not k: return ''
        import base64; return f"\n  🏷 Постачальник: <a href=\"{base64.b64decode(k).decode()[::-1]}\">відкрити в MyDrop</a>"
    items = '\n\n'.join(f"• <a href=\"{site()}/products/{p['slug']}/\">{h(p['name'])}</a>\n  Розмір: <b>{h(s)}</b> | Арт: <code>{h(p['art'])}</code> | К-сть: {k} шт. | <b>{money(p['price'] * k)}</b>{src(p)}" for p, s, k in lines)
    jar = f'банка, коментар «Замовлення {num}»' if S['pay_jar'] else 'реквізити надіслати клієнту'
    return (('🧪 <b>ПРОБНЕ — не відправляти</b>\n\n' if o['test'] else '') + f"🔥 <b>НОВЕ ЗАМОВЛЕННЯ #{num}</b>\n\n👤 <b>Клієнт:</b> {h(o['name'])}\n📞 <b>Телефон:</b> <a href=\"tel:+{n}\">{shown}</a>{f' ({op})' if op else ''}\n"
        f"💬 <b>Швидкий зв'язок:</b> <a href=\"https://t.me/+{n}\">Telegram</a> • <a href=\"viber://chat?number=%2B{n}\">Viber</a>\n"
        + ('🔕 <b>Дзвінок:</b> <b>НЕ ТЕЛЕФОНУВАТИ</b> (відправляти без підтвердження)\n' if o['no_call'] else '🔔 <b>Дзвінок:</b> Потрібен дзвінок для підтвердження\n')
        + f"📍 <b>Місто:</b> {h(o['city'])}\n📦 <b>Нова Пошта:</b> {h(o['warehouse'])}\n" + (f"💬 <b>Коментар:</b> <i>{h(o['comment'])}</i>\n" if o['comment'] else '')
        + f"\n🛒 <b>Товари ({len(lines)}):</b>\n{items}\n\n💰 <b>РАЗОМ ДО СПЛАТИ:</b> <b>{money(o['total'])}</b>\n"
        f"💳 <b>Спосіб оплати:</b> <b>Передоплата за доставку {money(o['prepay'])}</b> ({jar}) + накладений платіж {money(o['total'])} за товар\n🕒 <b>Час:</b> {now()}")

def lead(d):
    kind = 'Відгук' if d.get('kind') == 'review' else 'Запитання'
    name, text = txt(d, 'name', 80, 2, "Вкажіть імʼя"), txt(d, 'text', 1000, 5, 'Напишіть хоча б кілька слів')
    ph = txt(d, 'phone', 60); city, prod = txt(d, 'city', 80), txt(d, 'product', 200)
    if kind == 'Запитання': ph = '+' + phone(ph)
    try: r = min(max(int(d.get('rating') or 0), 0), 5)
    except (TypeError, ValueError): r = 0
    if r: text += f' (оцінка {r}/5)'
    msg = f"{'⭐ <b>Новий відгук</b>' if kind == 'Відгук' else '❓ <b>Нове запитання</b>'}\n\n🛍 {h(prod)}\n👤 {h(name)}{', ' + h(city) if city else ''}{chr(10) + '📞 ' + h(ph) if ph else ''}\n\n{h(text)}\n\n🕒 {now()}"
    with C.LOCK, db() as c:
        c.execute('INSERT INTO leads(kind,name,phone,city,text,product,created) VALUES(?,?,?,?,?,?,?)', (kind, name, ph, city, text, prod, now()))
        _queue(c, 'telegram', {'text': msg}); _queue(c, 'google', {'text': msg, 'page': txt(d, 'page', 300), 'fields': {'type': kind, 'name': name, 'phone': ph, 'city': city, 'message': text, 'product': prod, 'price': ''}})
    return {'ok': True}

def _queue(c, target, payload):
    if target == 'google' and not live(): return
    if target == 'telegram' and not all(tg()): return
    c.execute('INSERT INTO outbox(target,payload,next) VALUES(?,?,?)', (target, json.dumps(payload, ensure_ascii=False), time.time()))

def flush():
    for r in q('SELECT * FROM outbox WHERE sent=0 AND tries<12 AND next<=? ORDER BY id LIMIT 20', time.time()):
        try:
            p = json.loads(r['payload'])
            if r['target'] == 'telegram':
                tok, chat = tg()
                data = urllib.parse.urlencode({'chat_id': chat, 'parse_mode': 'HTML', 'disable_web_page_preview': 'true', 'text': p['text'][:4000]}).encode(); url = f'https://api.telegram.org/bot{tok}/sendMessage'; hd = {}
            else: data, url, hd = json.dumps(p, ensure_ascii=False).encode(), LEADS_URL, {'Content-Type': 'text/plain;charset=utf-8'}
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hd), timeout=30) as x: j = json.loads(x.read() or b'{}')
            if not j.get('ok'): raise RuntimeError('відповідь без ok')
            ex('UPDATE outbox SET sent=1, payload=\'\', error=NULL WHERE id=?', r['id'])
        except Exception as e:
            tok = tg()[0]; m = str(e)[:150]; m = m.replace(tok, '…') if tok else m
            ex('UPDATE outbox SET tries=tries+1, next=?, error=? WHERE id=?', time.time() + min(3600, 15 * 2 ** r['tries']), m, r['id'])
    ex('DELETE FROM outbox WHERE sent=1 AND id < (SELECT MAX(id) FROM outbox) - 200')
