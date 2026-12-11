"""Strict three-file data contract. An absent observation is never an observed zero."""
import csv
import hashlib
import io
import json
import re
from datetime import date, timedelta

from .errors import DomainError

CATALOG = ['sku', 'name', 'supplier_id', 'on_hand', 'on_order', 'arrival_date',
           'lead_days', 'pack_size', 'min_order', 'unit_cost_cents', 'unit_margin_cents']
SUPPLIERS = ['supplier_id', 'name', 'min_order_cents', 'freight_cents']
SALES = ['date', 'sku', 'units', 'availability']
ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False)


def integer(value, label, low=0, high=1_000_000):
    if isinstance(value, bool) or not re.fullmatch(r'\d+', str(value)):
        raise DomainError(f'{label}: use a whole non-negative number.')
    n = int(value)
    if n < low or n > high:
        raise DomainError(f'{label}: expected {low}–{high}.')
    return n


def day(value, label):
    try:
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
            raise ValueError
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        raise DomainError(f'{label}: use a real date in YYYY-MM-DD format.') from None


def text(value, label, identifier=False):
    s = value.strip()
    if not s or len(s) > 100 or any(ord(c) < 32 for c in s):
        raise DomainError(f'{label}: use 1–100 printable characters.')
    if identifier and not ID.fullmatch(s):
        raise DomainError(f'{label}: use a short alphanumeric identifier with . _ or - .')
    return s


def read_csv(value, headers, label, limit):
    if not isinstance(value, str) or len(value.encode()) > 3_000_000:
        raise DomainError(f'{label}: CSV must be smaller than 3 MB.')
    try:
        reader = csv.DictReader(io.StringIO(value.lstrip('\ufeff')), strict=True)
        if reader.fieldnames != headers:
            raise DomainError(f'{label}: expected columns {", ".join(headers)} in that order.')
        rows = []
        for i, row in enumerate(reader, 2):
            if len(rows) >= limit:
                raise DomainError(f'{label}: more than {limit} rows.')
            if None in row or any(v is None for v in row.values()):
                raise DomainError(f'{label} row {i}: inconsistent column count.')
            rows.append({k: v.strip() for k, v in row.items()})
        if not rows:
            raise DomainError(f'{label}: add at least one data row.')
        return rows
    except csv.Error as exc:
        raise DomainError(f'{label}: invalid CSV ({exc}).') from None


def parse_dataset(payload):
    as_of = day(payload['as_of'], 'Planning date')
    if not 2000 <= as_of.year <= 2100:
        raise DomainError('Planning date must be between 2000 and 2100.')
    name = text(payload['name'], 'Dataset name')
    suppliers = []
    seen = set()
    for row in read_csv(payload['suppliers_csv'], SUPPLIERS, 'Suppliers', 24):
        sid = text(row['supplier_id'], 'Supplier ID', True)
        if sid in seen:
            raise DomainError(f'Suppliers: duplicate supplier {sid}.')
        seen.add(sid)
        suppliers.append({'supplier_id': sid, 'name': text(row['name'], 'Supplier name'),
                          'min_order_cents': integer(row['min_order_cents'], 'Supplier minimum', high=100_000_000),
                          'freight_cents': integer(row['freight_cents'], 'Freight', high=1_000_000)})
    catalog = []
    skus = set()
    for row in read_csv(payload['catalog_csv'], CATALOG, 'Catalog', 24):
        sku = text(row['sku'], 'SKU', True)
        if sku in skus:
            raise DomainError(f'Catalog: duplicate SKU {sku}.')
        skus.add(sku)
        sid = text(row['supplier_id'], 'Supplier ID', True)
        if sid not in seen:
            raise DomainError(f'{sku}: supplier {sid} is missing from suppliers.csv.')
        item = {'sku': sku, 'name': text(row['name'], 'Product name'), 'supplier_id': sid}
        for key in ['on_hand', 'on_order', 'min_order']:
            item[key] = integer(row[key], f'{sku} {key}')
        item['lead_days'] = integer(row['lead_days'], f'{sku} lead time', 1, 42)
        item['pack_size'] = integer(row['pack_size'], f'{sku} case pack', 1, 10_000)
        for key in ['unit_cost_cents', 'unit_margin_cents']:
            item[key] = integer(row[key], f'{sku} {key}', 1, 1_000_000)
        item['arrival_date'] = None
        if item['on_order']:
            arrival = day(row['arrival_date'], f'{sku} inbound arrival')
            if not as_of <= arrival <= as_of + timedelta(days=365):
                raise DomainError(f'{sku}: pending inbound arrival must be on or after the planning date and within one year.')
            item['arrival_date'] = arrival.isoformat()
        elif row['arrival_date']:
            raise DomainError(f'{sku}: clear arrival_date when on_order is zero.')
        catalog.append(item)
    sales = []
    observed = set()
    for row in read_csv(payload['sales_csv'], SALES, 'Sales', 24 * 366):
        sku = row['sku']
        if sku not in skus:
            raise DomainError(f'Sales: unknown SKU {sku}.')
        d = day(row['date'], f'{sku} sale date')
        if not as_of - timedelta(days=366) <= d < as_of:
            raise DomainError(f'{sku}: sales dates must precede the planning date and cover at most 366 days.')
        key = (sku, d.isoformat())
        if key in observed:
            raise DomainError(f'Sales: duplicate {sku} on {d}.')
        observed.add(key)
        availability = row['availability'] or 'unknown'
        if availability not in ['in_stock', 'stockout', 'unknown']:
            raise DomainError(f'{sku}: availability must be in_stock, stockout or unknown.')
        sales.append({'date': d.isoformat(), 'sku': sku,
                      'units': integer(row['units'], f'{sku} units', high=10_000),
                      'availability': availability})
    for sku in skus:
        if not any(r['sku'] == sku for r in sales):
            raise DomainError(f'{sku}: supply at least one historical row.')
    dataset = {'as_of': as_of.isoformat(), 'catalog': sorted(catalog, key=lambda r: r['sku']),
               'suppliers': sorted(suppliers, key=lambda r: r['supplier_id']),
               'sales': sorted(sales, key=lambda r: (r['sku'], r['date']))}
    digest = hashlib.sha256(canonical(dataset).encode()).hexdigest()
    return {'name': name, 'fingerprint': digest, **dataset}


def series_for(dataset, sku):
    rows = {r['date']: r for r in dataset['sales'] if r['sku'] == sku}
    start = min(day(d, 'date') for d in rows)
    end = day(dataset['as_of'], 'date')
    out = []
    while start < end:
        row = rows.get(start.isoformat())
        out.append({'date': start.isoformat(), 'units': row['units'] if row else None,
                    'availability': row['availability'] if row else 'missing'})
        start += timedelta(days=1)
    return out


def quality(series):
    counts = {k: sum(r['availability'] == k for r in series)
              for k in ['in_stock', 'stockout', 'unknown', 'missing']}
    recent = series[-28:]
    recent_good = sum(r['availability'] == 'in_stock' for r in recent)
    reasons = []
    if len(series) < 70:
        reasons.append('At least 70 calendar days are needed for 42 training days and four validation weeks.')
    if counts['in_stock'] / len(series) < .8:
        reasons.append('Fewer than 80% of historical days have known in-stock availability.')
    if recent_good / len(recent) < .8:
        reasons.append('Fewer than 80% of the latest 28 days have known in-stock availability.')
    return {'days': len(series), 'counts': counts, 'recent_observed': recent_good,
            'eligible': not reasons, 'reasons': reasons,
            'observed_fraction': round(counts['in_stock'] / len(series), 4)}
