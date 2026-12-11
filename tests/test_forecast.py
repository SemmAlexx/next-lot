import copy
from datetime import date, timedelta

import numpy as np

from nextlot.data import series_for
from nextlot.forecast import filled_training, inventory_paths, predict, rolling_validation, scenario_paths


def history(values):
    start = date(2026, 1, 1)
    return [{'date': (start + timedelta(days=i)).isoformat(), 'units': v, 'availability': 'in_stock'}
            for i, v in enumerate(values)]


def test_mean_and_weekday_models_match_known_mathematics():
    s = history(([1, 2, 3, 4, 5, 6, 7] * 14))
    start = date.fromisoformat(s[-1]['date']) + timedelta(days=1)
    np.testing.assert_allclose(predict('trailing_mean', s, start, 7), [4] * 7)
    np.testing.assert_allclose(predict('weekday_mean', s, start, 7), [1, 2, 3, 4, 5, 6, 7])


def test_croston_sba_constant_interval_independent_oracle():
    s = history([0, 0, 0, 8] * 25)
    np.testing.assert_allclose(predict('croston_sba', s, date(2026, 5, 1), 10), [1.9] * 10)
    np.testing.assert_allclose(predict('croston_sba', history([0] * 100), date(2026, 5, 1), 10), [0] * 10)


def test_imputation_uses_only_earlier_observed_values():
    s = history([2] * 30)
    s[8].update(units=0, availability='stockout')
    s[9].update(units=None, availability='missing')
    assert filled_training(s)[8] == 2 and filled_training(s)[9] == 2
    changed = copy.deepcopy(s)
    for row in changed[10:]:
        row['units'] = 999
    np.testing.assert_array_equal(filled_training(s)[:10], filled_training(changed)[:10])


def test_rolling_origins_have_no_future_leakage(dataset):
    s = series_for(dataset, 'FLD-01')
    original, _ = rolling_validation(s)
    changed = copy.deepcopy(s)
    for row in changed[-7:]:
        row['units'] = 9999
    modified, _ = rolling_validation(changed)
    for a, b in zip(original, modified):
        # Even the final fold's predictions must stay unchanged when only final outcomes change.
        assert [p['predicted'] for p in a['points']] == [p['predicted'] for p in b['points']]
        assert [p['actual'] for p in a['points'][:-7]] == [p['actual'] for p in b['points'][:-7]]


def test_stockout_days_are_excluded_and_zero_denominator_is_undefined():
    s = history([0] * 100)
    s[-3].update(availability='stockout')
    results, _ = rolling_validation(s)
    for m in results:
        assert m['observations'] == 27 and m['wape'] is None and m['mae'] == 0
        assert all(p['date'] != s[-3]['date'] for p in m['points'])


def test_scenario_seed_is_reproducible(dataset):
    s = series_for(dataset, 'FLD-02'); _, m = rolling_validation(s)
    args = (s, m, date(2026, 12, 11), 24, 'same-source-sku-horizon')
    f, p = scenario_paths(*args); f2, p2 = scenario_paths(*args)
    np.testing.assert_array_equal(f, f2); np.testing.assert_array_equal(p, p2)
    assert p.shape == (256, 24) and np.all(p >= 0)


def test_timed_receipts_do_not_repair_earlier_lost_sales():
    item = {'on_hand': 2, 'on_order': 4, 'arrival_date': '2026-12-13', 'lead_days': 3}
    demand = np.array([[3, 3, 3, 3, 3]], dtype=float)
    zero = inventory_paths(demand, item, date(2026, 12, 11), 0)
    buy = inventory_paths(demand, item, date(2026, 12, 11), 6)
    assert zero['expected_lost_units'] == 9
    assert buy['expected_lost_units'] == 4 and buy['pre_arrival_lost_units'] == 4
    np.testing.assert_array_equal(buy['stock_path'], [[0, 0, 1, 4, 1]])


def test_inbound_after_horizon_cannot_fund_current_demand():
    item = {'on_hand': 0, 'on_order': 100, 'arrival_date': '2027-01-01', 'lead_days': 1}
    result = inventory_paths(np.ones((2, 4)), item, date(2026, 12, 11), 0)
    assert result['expected_lost_units'] == 4
