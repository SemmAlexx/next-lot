import copy

import pytest

from nextlot.data import parse_dataset, quality, series_for
from nextlot.errors import DomainError


def test_original_fixtures_distinguish_missing_censored_and_new(dataset):
    assert len(dataset['catalog']) == 8 and len(dataset['sales']) == 855
    assert quality(series_for(dataset, 'FLD-03'))['counts']['missing'] == 3
    blocked = {i['sku'] for i in dataset['catalog'] if not quality(series_for(dataset, i['sku']))['eligible']}
    assert blocked == {'FLD-07', 'FLD-08'}
    q = quality(series_for(dataset, 'FLD-01'))
    assert q['counts']['stockout'] == 3 and q['counts']['in_stock'] == 117


def test_fingerprint_normalizes_row_order_but_not_demand(source):
    original = parse_dataset(source)
    lines = source['sales_csv'].splitlines()
    reordered = {**source, 'sales_csv': '\n'.join([lines[0], *reversed(lines[1:])]) + '\n', 'name': 'Renamed source'}
    assert parse_dataset(reordered)['fingerprint'] == original['fingerprint']
    fields = lines[1].split(','); fields[2] = str(int(fields[2]) + 1)
    changed = {**source, 'sales_csv': '\n'.join([lines[0], ','.join(fields), *lines[2:]])}
    assert parse_dataset(changed)['fingerprint'] != original['fingerprint']


@pytest.mark.parametrize('mutation,match', [
    ('duplicate', 'duplicate'), ('unknown_sku', 'unknown SKU'), ('future', 'precede'),
    ('negative', 'whole non-negative'), ('bad_availability', 'availability'),
    ('fractional', 'whole non-negative'), ('unknown_supplier', 'missing'),
    ('inbound_without_date', 'real date'), ('duplicate_supplier', 'duplicate supplier'),
    ('header', 'expected columns'), ('extra_column', 'column count'),
])
def test_invalid_related_inputs_are_rejected(source, mutation, match):
    p = copy.deepcopy(source)
    rows = p['sales_csv'].splitlines()
    fields = rows[1].split(',')
    if mutation == 'duplicate':
        p['sales_csv'] += rows[1] + '\n'
    elif mutation == 'unknown_sku':
        fields[1] = 'NO-SUCH-SKU'
    elif mutation == 'future':
        fields[0] = p['as_of']
    elif mutation == 'negative':
        fields[2] = '-1'
    elif mutation == 'fractional':
        fields[2] = '1.4'
    elif mutation == 'bad_availability':
        fields[3] = 'probably'
    elif mutation == 'unknown_supplier':
        p['catalog_csv'] = p['catalog_csv'].replace('NORTH', 'OTHER')
    elif mutation == 'inbound_without_date':
        p['catalog_csv'] = p['catalog_csv'].replace('2026-12-20', '')
    elif mutation == 'duplicate_supplier':
        p['suppliers_csv'] += p['suppliers_csv'].splitlines()[1] + '\n'
    elif mutation == 'header':
        p['sales_csv'] = p['sales_csv'].replace('date,sku', 'day,sku', 1)
    elif mutation == 'extra_column':
        fields.append('unexpected')
    if mutation in ['unknown_sku', 'future', 'negative', 'fractional', 'bad_availability', 'extra_column']:
        p['sales_csv'] = '\n'.join([rows[0], ','.join(fields), *rows[2:]])
    with pytest.raises(DomainError, match=match):
        parse_dataset(p)
