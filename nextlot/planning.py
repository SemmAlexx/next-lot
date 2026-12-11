"""Finite candidate purchasing model solved by HiGHS through SciPy MILP."""
import math
from datetime import date, timedelta

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .data import integer, quality, series_for
from .errors import DomainError
from .forecast import inventory_paths, rolling_validation, scenario_paths

ALGORITHM = 'next-lot-1.0.0'


def parameters(values):
    return {'budget_cents': integer(values.get('budget_cents'), 'Budget', 0, 10_000_000),
            'review_days': integer(values.get('review_days', 14), 'Review interval', 7, 28),
            'percentile': integer(values.get('percentile', 90), 'Planning percentile', 50, 99)}


def compact_flow(flow):
    return {k: round(v, 4) for k, v in flow.items()
            if k not in ['stock_path', 'losses', 'before_losses']}


def prepare_lines(dataset, params):
    start = date.fromisoformat(dataset['as_of'])
    supplier_map = {s['supplier_id']: s for s in dataset['suppliers']}
    lines = []
    for item in dataset['catalog']:
        history = series_for(dataset, item['sku'])
        q = quality(history)
        line = {**item, 'supplier_name': supplier_map[item['supplier_id']]['name'],
                'quality': q, 'history': history, 'eligible': q['eligible'],
                'reasons': q['reasons'][:], 'quantity': 0, 'options': [],
                'arrival_new': (start + timedelta(days=item['lead_days'])).isoformat()}
        if not q['eligible']:
            lines.append(line)
            continue
        validation, selected = rolling_validation(history)
        horizon = item['lead_days'] + params['review_days']
        forecast, paths = scenario_paths(history, selected, start, horizon,
                                         dataset['fingerprint'] + ':' + item['sku'] + ':' + str(horizon))
        base = inventory_paths(paths, item, start, 0)
        post_receipt_shortage = np.maximum(0, base['losses'] - base['before_losses'])
        target = int(math.ceil(float(np.quantile(post_receipt_shortage, params['percentile'] / 100))))
        max_lots = max(math.ceil(target / item['pack_size']),
                       math.ceil(item['min_order'] / item['pack_size'])) if target else 0
        line.update({'validation': validation, 'selected_model': selected['model'],
                     'selected_label': selected['label'], 'mae': selected['mae'],
                     'wape': selected['wape'], 'validation_days': selected['observations'],
                     'horizon': horizon, 'daily_mean': float(np.mean(forecast)),
                     'demand_p10': float(np.quantile(paths.sum(axis=1), .1)),
                     'demand_p50': float(np.quantile(paths.sum(axis=1), .5)),
                     'demand_p90': float(np.quantile(paths.sum(axis=1), .9)),
                     'target_quantity': target, 'without_order': compact_flow(base),
                     'forecast': [{'date': (start + timedelta(days=i)).isoformat(),
                                   'mean': round(float(forecast[i]), 4),
                                   'p10': round(float(np.quantile(paths[:, i], .1)), 4),
                                   'p90': round(float(np.quantile(paths[:, i], .9)), 4)}
                                  for i in range(horizon)]})
        if max_lots > 128:
            line['eligible'] = False
            line['reasons'] = ['Required candidate range exceeds 128 case packs. Use a larger case pack or an external planning model.']
            lines.append(line)
            continue
        quantities = [0] + [i * item['pack_size'] for i in range(1, max_lots + 1)
                            if i * item['pack_size'] >= item['min_order']]
        for quantity in quantities:
            flow = inventory_paths(paths, item, start, quantity)
            avoided = max(0, base['expected_lost_units'] - flow['expected_lost_units'])
            line['options'].append({'quantity': quantity, 'merchandise_cents': quantity * item['unit_cost_cents'],
                                    'avoided_weighted_cents': avoided * item['unit_margin_cents'],
                                    **compact_flow(flow)})
        lines.append(line)
    return lines


def optimize(lines, suppliers, budget_cents):
    choices = [(i, o) for i, line in enumerate(lines) if line['eligible'] for o in line['options']]
    active_suppliers = [s for s in suppliers
                        if any(lines[i]['supplier_id'] == s['supplier_id'] and o['quantity']
                               for i, o in choices)]
    n = len(choices) + len(active_suppliers)
    if not choices:
        return {line['sku']: 0 for line in lines}, {'engine': 'HiGHS / scipy.optimize.milp',
                'status': 'no_eligible_items', 'candidate_count': 0, 'objective': 0.0, 'gap': 0.0}
    c = np.zeros(n)
    spend = np.zeros(n)
    for j, (_, option) in enumerate(choices):
        spend[j] = option['merchandise_cents']
        # Gross margin is a user-supplied shortage weight, not a claim of realized profit.
        c[j] = -option['avoided_weighted_cents'] + .000001 * spend[j]
    constraints = []
    low = []
    high = []
    for i, line in enumerate(lines):
        if line['eligible']:
            row = np.array([1 if k == i else 0 for k, _ in choices] + [0] * len(active_suppliers))
            constraints.append(row); low.append(1); high.append(1)
    for k, supplier in enumerate(active_suppliers):
        y = len(choices) + k
        matching = [j for j, (i, o) in enumerate(choices)
                    if lines[i]['supplier_id'] == supplier['supplier_id'] and o['quantity']]
        spend[y] = supplier['freight_cents']
        c[y] = .000001 * supplier['freight_cents']
        # y is one iff at least one nonzero candidate for this supplier is chosen.
        link = np.zeros(n); link[matching] = 1; link[y] = -len(matching)
        constraints.append(link); low.append(-np.inf); high.append(0)
        link2 = np.zeros(n); link2[matching] = 1; link2[y] = -1
        constraints.append(link2); low.append(0); high.append(np.inf)
        minimum = np.zeros(n)
        for j in matching:
            minimum[j] = choices[j][1]['merchandise_cents']
        minimum[y] = -supplier['min_order_cents']
        constraints.append(minimum); low.append(0); high.append(np.inf)
    constraints.append(spend); low.append(0); high.append(budget_cents)
    result = milp(c, integrality=np.ones(n), bounds=Bounds(np.zeros(n), np.ones(n)),
                  constraints=LinearConstraint(np.array(constraints), np.array(low), np.array(high)),
                  options={'time_limit': 15, 'mip_rel_gap': 0.0})
    if result.status != 0 or result.x is None:
        raise DomainError('The solver did not prove an optimal candidate plan within 15 seconds. No draft was saved.', 503)
    selected = {line['sku']: 0 for line in lines}
    for j, (i, option) in enumerate(choices):
        if result.x[j] > .5:
            selected[lines[i]['sku']] = option['quantity']
    return selected, {'engine': 'HiGHS / scipy.optimize.milp', 'status': 'optimal',
                      'candidate_count': len(choices), 'objective': float(-result.fun),
                      'gap': float(result.mip_gap or 0)}


def summarize(lines, suppliers, quantities, params):
    known = {line['sku'] for line in lines}
    if set(quantities) != known:
        raise DomainError('Supply exactly one quantity for every SKU in the plan.')
    supplier_totals = {}
    units = 0
    avoided = 0.0
    before = 0.0
    lost = 0.0
    for line in lines:
        qty = integer(quantities[line['sku']], f"{line['sku']} quantity")
        if not line['eligible']:
            if qty:
                raise DomainError(f"{line['sku']}: blocked items cannot be ordered.")
            line['quantity'] = 0
            continue
        option = next((o for o in line['options'] if o['quantity'] == qty), None)
        if option is None:
            raise DomainError(f"{line['sku']}: choose zero or a case-pack quantity within the shown candidate range and minimum.")
        line.update({'quantity': qty, 'chosen': option})
        if qty:
            sid = line['supplier_id']
            supplier_totals[sid] = supplier_totals.get(sid, 0) + option['merchandise_cents']
        units += qty
        avoided += option['avoided_weighted_cents']
        before += option['pre_arrival_lost_units']
        lost += option['expected_lost_units']
    orders = []
    for s in suppliers:
        merchandise = supplier_totals.get(s['supplier_id'], 0)
        if merchandise:
            if merchandise < s['min_order_cents']:
                raise DomainError(f"{s['name']}: merchandise subtotal must meet the ${s['min_order_cents'] / 100:,.2f} supplier minimum.")
            orders.append({**s, 'merchandise_cents': merchandise,
                           'total_cents': merchandise + s['freight_cents']})
    total = sum(o['total_cents'] for o in orders)
    if total > params['budget_cents']:
        raise DomainError(f"Proposal exceeds the cash budget by ${(total - params['budget_cents']) / 100:,.2f}, including freight.")
    return {'total_cents': total, 'merchandise_cents': sum(o['merchandise_cents'] for o in orders),
            'freight_cents': sum(o['freight_cents'] for o in orders),
            'remaining_cents': params['budget_cents'] - total, 'units': units,
            'ordered_skus': sum(quantities[sku] > 0 for sku in quantities),
            'blocked_skus': sum(not line['eligible'] for line in lines),
            'avoided_weighted_cents': round(avoided, 2),
            'expected_lost_units': round(lost, 2), 'pre_arrival_lost_units': round(before, 2),
            'suppliers': orders}


def build_plan(dataset, values):
    params = parameters(values)
    lines = prepare_lines(dataset, params)
    selected, solver = optimize(lines, dataset['suppliers'], params['budget_cents'])
    summary = summarize(lines, dataset['suppliers'], selected, params)
    return {'algorithm': ALGORITHM, 'dataset_fingerprint': dataset['fingerprint'],
            'dataset_name': dataset['name'], 'as_of': dataset['as_of'], 'parameters': params,
            'lines': lines, 'summary': summary, 'solver': solver,
            'suppliers': dataset['suppliers'], 'state': 'draft', 'revision': 1}
