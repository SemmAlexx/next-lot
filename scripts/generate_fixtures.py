"""Original deterministic synthetic planning inputs. No customer data."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / 'fixtures'
ROOT.mkdir(exist_ok=True)


def write(name, fields, rows):
    with (ROOT / name).open('w', newline='') as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader(); writer.writerows(rows)


suppliers = [
    {'supplier_id': 'NORTH', 'name': 'Northline Works', 'min_order_cents': 35000, 'freight_cents': 2800},
    {'supplier_id': 'FORM', 'name': 'Form & Field', 'min_order_cents': 24000, 'freight_cents': 1800},
    {'supplier_id': 'WELL', 'name': 'Wellmade Studio', 'min_order_cents': 18000, 'freight_cents': 2200},
]
items = [
    ('FLD-01', 'Pour-over kettle', 'NORTH', 38, 24, '2026-12-20', 18, 6, 12, 2400, 2800, 4.2, 'weekly'),
    ('FLD-02', 'Stoneware mug', 'FORM', 54, 0, '', 10, 12, 24, 650, 1350, 9.0, 'weekly'),
    ('FLD-03', 'Linen table runner', 'FORM', 22, 0, '', 14, 8, 16, 1100, 1900, 2.6, 'steady'),
    ('FLD-04', 'Oak serving board', 'NORTH', 14, 12, '2026-12-17', 21, 4, 8, 1800, 2200, 1.7, 'steady'),
    ('FLD-05', 'Replacement filter', 'WELL', 12, 0, '', 7, 10, 20, 280, 520, 1.1, 'intermittent'),
    ('FLD-06', 'Glass carafe', 'WELL', 42, 0, '', 12, 6, 12, 1400, 2100, 2.2, 'steady'),
    ('FLD-07', 'Ribbed storage jar', 'FORM', 5, 0, '', 14, 12, 24, 800, 1400, 4.0, 'censored'),
    ('FLD-08', 'Travel tumbler · new', 'NORTH', 18, 0, '', 21, 6, 12, 1600, 2400, 3.0, 'new'),
]
catalog = []
sales = []
start = date(2026, 8, 13)
for index, item in enumerate(items):
    sku, name, sid, stock, inbound, arrival, lead, pack, minimum, cost, margin, mean, pattern = item
    catalog.append(dict(zip(['sku', 'name', 'supplier_id', 'on_hand', 'on_order', 'arrival_date',
                             'lead_days', 'pack_size', 'min_order', 'unit_cost_cents', 'unit_margin_cents'],
                            item[:11])))
    rng = random.Random(4080 + index)
    for i in range(120):
        if pattern == 'new' and i < 102:
            continue
        d = start + timedelta(days=i)
        if pattern == 'intermittent':
            units = rng.randint(2, 8) if rng.random() < .22 else 0
        elif pattern == 'weekly':
            lift = 1.85 if d.weekday() in [4, 5] else .72
            units = max(0, round(mean * lift + rng.gauss(0, mean * .13)))
        else:
            units = max(0, round(mean + rng.gauss(0, .75)))
        availability = 'in_stock'
        if pattern == 'censored' and (i % 7 < 3 or i > 110):
            availability = 'stockout' if i % 2 else 'unknown'
            units = min(units, 1)
        if sku == 'FLD-03' and i in [42, 64, 89]:
            continue  # Real missing rows, distinct from zero-sale observed days.
        if sku == 'FLD-01' and i in [18, 47, 72]:
            availability = 'stockout'; units = 0
        sales.append({'date': d.isoformat(), 'sku': sku, 'units': units, 'availability': availability})
write('catalog.csv', list(catalog[0]), catalog)
write('suppliers.csv', list(suppliers[0]), suppliers)
write('sales.csv', ['date', 'sku', 'units', 'availability'], sales)
print(f'Original fixtures: {len(catalog)} SKUs, {len(suppliers)} suppliers, {len(sales)} daily rows.')
