"""Small explicit baselines, rolling origins and conditional residual sensitivity paths."""
import hashlib
from datetime import date, timedelta

import numpy as np

MODELS = ['trailing_mean', 'weekday_mean', 'croston_sba']
LABELS = {'trailing_mean': 'Trailing mean · 28 days', 'weekday_mean': 'Weekday mean · 8 weeks',
          'croston_sba': 'Croston-SBA · α 0.1'}


def filled_training(series):
    """Only earlier actually observed values can fill an unavailable day."""
    observed = []
    filled = []
    for row in series:
        d = date.fromisoformat(row['date'])
        if row['availability'] == 'in_stock':
            value = float(row['units'])
            observed.append((d, value))
        else:
            weekday = [v for when, v in observed if when.weekday() == d.weekday()][-8:]
            recent = [v for when, v in observed if (d - when).days <= 28]
            pool = weekday or recent
            value = float(np.mean(pool)) if pool else 0.0
        filled.append(value)
    return np.array(filled, dtype=float)


def predict(model, training, start, horizon):
    values = filled_training(training)
    if model == 'trailing_mean':
        return np.full(horizon, np.mean(values[-28:]))
    if model == 'weekday_mean':
        dates = [date.fromisoformat(r['date']) for r in training]
        return np.array([np.mean([v for d, v in zip(dates, values)
                                  if d.weekday() == (start + timedelta(days=i)).weekday()][-8:])
                         for i in range(horizon)])
    if model == 'croston_sba':
        indices = np.flatnonzero(values > 0)
        if not len(indices):
            return np.zeros(horizon)
        first = int(indices[0])
        size, interval, previous = values[first], float(first + 1), first
        for idx in indices[1:]:
            size = .1 * values[idx] + .9 * size
            interval = .1 * (int(idx) - previous) + .9 * interval
            previous = int(idx)
        return np.full(horizon, .95 * size / interval)
    raise ValueError(model)


def rolling_validation(series):
    results = []
    for model in MODELS:
        points = []
        for offset in [28, 21, 14, 7]:
            cutoff = len(series) - offset
            test = series[cutoff:cutoff + 7]
            preds = predict(model, series[:cutoff], date.fromisoformat(test[0]['date']), 7)
            for row, p in zip(test, preds):
                if row['availability'] == 'in_stock':
                    points.append({'date': row['date'], 'origin': test[0]['date'],
                                   'actual': row['units'], 'predicted': round(float(p), 6)})
        errors = [r['predicted'] - r['actual'] for r in points]
        total = sum(r['actual'] for r in points)
        results.append({'model': model, 'label': LABELS[model], 'observations': len(points),
                        'mae': float(np.mean(np.abs(errors))),
                        'bias': float(np.mean(errors)),
                        'wape': sum(abs(e) for e in errors) / total if total else None,
                        'points': points})
    # Stable ties favor the simpler trailing mean. Metrics concern observed selection folds.
    selected = min(results, key=lambda r: (round(r['mae'], 8), MODELS.index(r['model'])))
    return results, selected


def scenario_paths(series, selected, start, horizon, seed_material):
    forecast = predict(selected['model'], series, start, horizon)
    residuals = np.array([p['actual'] - p['predicted'] for p in selected['points']])
    seed = int.from_bytes(hashlib.sha256(seed_material.encode()).digest()[:8], 'big')
    rng = np.random.default_rng(seed)
    paths = np.maximum(0, forecast + rng.choice(residuals, size=(256, horizon)))
    return forecast, paths


def inventory_paths(demand, item, start, quantity):
    """Daily lost-sales stock flow. Receipts arrive at the beginning of their day."""
    n, horizon = demand.shape
    stock = np.full(n, float(item['on_hand']))
    losses = np.zeros(n)
    before_receipt = np.zeros(n)
    balances = []
    inbound_day = ((date.fromisoformat(item['arrival_date']) - start).days
                   if item['arrival_date'] else -1)
    for i in range(horizon):
        if i == inbound_day:
            stock += item['on_order']
        if i == item['lead_days']:
            stock += quantity
        missed = np.maximum(0, demand[:, i] - stock)
        losses += missed
        if i < item['lead_days']:
            before_receipt += missed
        stock = np.maximum(0, stock - demand[:, i])
        balances.append(stock.copy())
    return {'losses': losses, 'before_losses': before_receipt,
            'expected_lost_units': float(np.mean(losses)),
            'pre_arrival_lost_units': float(np.mean(before_receipt)),
            'end_stock_p10': float(np.quantile(stock, .1)),
            'end_stock_p50': float(np.quantile(stock, .5)),
            'end_stock_p90': float(np.quantile(stock, .9)),
            'stock_path': np.array(balances).T}
