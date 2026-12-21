# -*- coding: utf-8 -*-
"""Бренди магазину URBAN і розпізнавання бренду в назві товару постачальника.

Правило публікації брендового товару (рішення власника 13.12.2026):
  товар з назвою бренду потрапляє на сайт ЛИШЕ якщо для нього є запис у tools/data/brand_proofs.json
  (підтвердження оригінальності від постачальника). Без підтвердження — у чергу tools/data/pending_brand.json,
  на сайті не публікується і за оригінал не видається.
"""
import re

# slug → (назва на сайті, регулярний вираз для пошуку в назві/описі постачальника)
BRANDS = {
    'nike':             ('Nike',            r'\bnike\b|найк'),
    'adidas':           ('Adidas',          r'\badidas\b|адідас|адидас'),
    'puma':             ('Puma',            r'\bpuma\b|пума'),
    'new-balance':      ('New Balance',     r'new\s*balance|\bnb\s?\d{3}\b'),
    'the-north-face':   ('The North Face',  r'north\s*face|\btnf\b'),
    'columbia':         ('Columbia',        r'columbia|columbua|коламбія'),
    'tommy-hilfiger':   ('Tommy Hilfiger',  r'tommy|hilfiger'),
    'calvin-klein':     ('Calvin Klein',    r'calvin|\bck\b'),
    'lacoste':          ('Lacoste',         r'lacoste|лакост'),
    'hugo-boss':        ('Hugo Boss',       r'\bhugo\b|\bboss\b|\bhug\b'),
    'jordan':           ('Jordan',          r'\bjordan\b|джордан'),
    'reebok':           ('Reebok',          r'reebok|рібок'),
    'champion':         ('Champion',        r'champion'),
    'ea7':              ('EA7',             r'\bea7\b|emporio\s*armani\s*ea7'),
}

# Інші бренди, які трапляються в асортименті постачальників. Їх не продаємо без підтвердження,
# але й не публікуємо як «без бренду» — щоб чужий бренд не потрапив на сайт непомітно.
OTHER_BRANDS = r'moncler|armani|stone\s*island|ralph|polo\b|loro|burberry|burb\b|monc\b|guess|diesel|amiri|palm\s*angels|stussy|стуссі|supreme|bape|corteiz|trapstar|vetements|carhartt|кархарт|arc.?teryx|patagonia|prada|dior|gucci|guc\b|balenc|chrome\s*hearts|karl|lagerfeld|valentino|canada\s*goose|c\.?\s*p\.?\s*company|marcelo\s*burlon|miu\b|celine|brunello|stefano|vivienne|lonsdale|sad\s*boyz|converse|dickies|levi|under\s*armour|kappa|salomon|merrell|ugg\b|vans\b|ami\b|mertra|alo\b|saint\b|dolce|chrom\b|polar\b|полар|manto|terrex|new\s*york|\bny\b'

# Замасковані чужі бренди (скорочення, «Stone», «Bb», «Tom», дизайнерські марки) і чужі персонажі/ліцензійні принти.
# Такі товари не публікуються як «без бренду»: це копії з чужою символікою.
DISGUISED = r"emporio|\bprad|lanvin|gal+ary|billionaire|mowalola|cort[ie]+z|\bbss\b|\boff\b|heaven|\b2y\b|black\s*palm|i\s*hate\s*stars|fred\s*perry|moncl|monkl|\bdime\b|stone\s*is|cp\s*comp|herm[eè]s|\bstone\b|\bbb\b|\btom\b|\bax\b|evisu|margiela|comme\s*des|gar[cç]ons|\berd\b|enfants\s*riches|vlone|\bsyna|rhude|fear\s*of\s*god|essentials|off.?white|balmain|givenchy|versace|fendi|louis|\blv\b|chanel|\bysl\b|bottega|kenzo|gallery\s*dept|hellstar|sp5der|broken\s*planet|represent|cav\s*empt|acne|rick\s*owens|yohji|dsquared|plein|\bzara\b|\bh&m\b|marvel|disney|naruto|pok[eé]mon|star\s*wars|harry\s*potter|simpson|morty|batman|spider.?man|joker|mickey|sonic|mario|dragon\s*ball|one\s*piece|attack\s*on|berserk|jojo|demon\s*slayer|hello\s*kitty|nirvana|metallica|ac/dc|rammstein|anime|аніме|бетмен|джокер|наруто|\bmm6\b|\bcp\b|saint\s*laurent|amiri|stussy|bape|purple\s*brand|ksubi|true\s*religion|ed\s*hardy|von\s*dutch|denim\s*tears|corteiz|\bdsq|\bpp\b|\bami\b|\bnf\b|\bad\b|\bth\b|\blc\b|\bcg\b|\bmk\b|\bms\b"
# Непристойні написи — не продаємо.
OBSCENE = r"зверху\s+на|оголен|\bгол[аі]\b|секс|\bsex|nude|18\+|\bфак\b|fuck|(?<![а-яіїєґ])ху[йяєї]|пизд|(?<![а-яіїєґ])[єе]ба[нлт]|(?<![а-яіїєґ])бля|сука\b"
# Ознаки, що сам постачальник називає товар копією.
REPLICA_WORDS = r"як\s+в\s+оригінал|ідентичн\S*\s+оригінал|сітка\s+оригінал|репліка|replica|копія\s+1|1\s*[:в]\s*1|\blux\b|люкс\s+якіст|premium\s+якіст|топ\s+якіст"

_RX = {k: re.compile(v[1], re.I) for k, v in BRANDS.items()}
_OTHER = re.compile(OTHER_BRANDS, re.I)
_DIS = re.compile(DISGUISED, re.I)
_OBS = re.compile(OBSCENE, re.I)
_REP = re.compile(REPLICA_WORDS, re.I)

def disguised(text):
    """Чи є в назві замаскований чужий бренд / ліцензійний персонаж / непристойний напис."""
    t = text or ''
    return bool(_DIS.search(t) or _OBS.search(t))

def replica_declared(text):
    """Постачальник сам пише, що це копія («як в оригіналі», «репліка», «1:1», «люкс якість»)."""
    return bool(_REP.search(text or ''))

def detect(text):
    """Повертає (slug бренду зі списку або None, чи згадано інший сторонній бренд)."""
    t = text or ''
    for slug, rx in _RX.items():
        if rx.search(t):
            return slug, False
    return None, bool(_OTHER.search(t))

def name(slug):
    return BRANDS[slug][0] if slug in BRANDS else ''
