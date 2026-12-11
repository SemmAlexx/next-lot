import itertools
import random

import pytest

from nextlot.errors import DomainError
from nextlot.planning import build_plan, optimize, summarize


@pytest.mark.parametrize('seed', range(15))
def test_milp_matches_exhaustive_oracle_with_freight_and_supplier_minimums(seed):
    rng = random.Random(seed)
    suppliers = [{'supplier_id': 'A', 'name': 'A', 'min_order_cents': 400, 'freight_cents': 85},
                 {'supplier_id': 'B', 'name': 'B', 'min_order_cents': 250, 'freight_cents': 55}]
    lines = []
    for i in range(3):
        unit = rng.randint(60, 170)
        lines.append({'sku': str(i), 'supplier_id': 'A' if i < 2 else 'B', 'eligible': True,
                      'options': [{'quantity': q, 'merchandise_cents': q * unit,
                                   'avoided_weighted_cents': min(q, rng.randint(2, 5)) * (300 + i * 120)}
                                  for q in [0, 2, 4, 6]]})
    budget = rng.randint(400, 1700)
    best = float('-inf')
    for combo in itertools.product(*(l['options'] for l in lines)):
        amounts = {s['supplier_id']: sum(o['merchandise_cents'] for l, o in zip(lines, combo)
                                         if l['supplier_id'] == s['supplier_id']) for s in suppliers}
        if any(0 < amounts[s['supplier_id']] < s['min_order_cents'] for s in suppliers):
            continue
        spend = sum(amounts.values()) + sum(s['freight_cents'] for s in suppliers if amounts[s['supplier_id']])
        if spend <= budget:
            best = max(best, sum(o['avoided_weighted_cents'] for o in combo) - .000001 * spend)
    selected, result = optimize(lines, suppliers, budget)
    assert result['status'] == 'optimal' and result['gap'] == 0
    assert result['objective'] == pytest.approx(best, abs=1e-6)


def test_real_fixture_plan_has_feasible_packs_and_blocked_skus(dataset):
    p = build_plan(dataset, {'budget_cents': 240000, 'review_days': 14, 'percentile': 90})
    assert p['summary']['total_cents'] <= 240000
    assert p['summary']['units'] > 0 and p['summary']['blocked_skus'] == 2
    for l in p['lines']:
        if not l['eligible']:
            assert l['quantity'] == 0
        elif l['quantity']:
            assert l['quantity'] % l['pack_size'] == 0 and l['quantity'] >= l['min_order']
    for s in p['summary']['suppliers']:
        assert s['merchandise_cents'] >= s['min_order_cents']


def test_zero_budget_is_feasible_no_purchase_not_a_fake_failure(dataset):
    p = build_plan(dataset, {'budget_cents': 0, 'review_days': 14, 'percentile': 90})
    assert p['summary']['total_cents'] == 0 and p['summary']['units'] == 0


def test_large_candidate_range_blocks_instead_of_silent_truncation(dataset):
    dataset['catalog'][0].update(pack_size=1, on_hand=0, on_order=0, arrival_date=None)
    for r in dataset['sales']:
        if r['sku'] == dataset['catalog'][0]['sku']:
            r['units'] = 200
    p = build_plan(dataset, {'budget_cents': 240000, 'review_days': 14, 'percentile': 90})
    line = p['lines'][0]
    assert not line['eligible'] and '128' in line['reasons'][0] and line['quantity'] == 0
