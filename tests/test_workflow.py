import concurrent.futures
import csv
import io
import json

import pytest
from fastapi.testclient import TestClient

from nextlot.app import create_app
from nextlot.errors import DomainError
from nextlot.store import Store


def review(plan):
    return {'revision': plan['revision'], 'note': 'Checked terms, quantities and arrival risk.', 'recorded_by': 'Synthetic buyer'}


def test_review_approval_csv_and_restart_are_real(client, plan, tmp_path):
    pid = plan['id']
    assert client.get(f'/api/plans/{pid}/purchase-proposal.csv').status_code == 409
    quantities = {l['sku']: l['quantity'] for l in plan['lines']}
    # A real feasible override is a deliberate hold of the whole proposal.
    zero = {sku: 0 for sku in quantities}
    changed = client.put(f'/api/plans/{pid}/quantities', json={**review(plan), 'quantities': zero})
    assert changed.status_code == 200, changed.text
    assert changed.json()['summary']['units'] == 0
    restored = client.put(f'/api/plans/{pid}/quantities', json={**review(changed.json()), 'quantities': quantities})
    assert restored.status_code == 200
    approved = client.post(f'/api/plans/{pid}/approve', json=review(restored.json()))
    assert approved.status_code == 200, approved.text
    exported = client.get(f'/api/plans/{pid}/purchase-proposal.csv')
    rows = list(csv.DictReader(io.StringIO(exported.text)))
    assert sum(int(r['merchandise_cents']) + int(r['supplier_freight_cents']) for r in rows) == approved.json()['summary']['total_cents']
    assert len(rows) == approved.json()['summary']['ordered_skus']
    assert all(r['status'] == 'approved_proposal_not_sent' for r in rows)
    assert client.put(f'/api/plans/{pid}/quantities', json={**review(approved.json()), 'quantities': quantities}).status_code == 409
    # A fresh process-facing app instance has its own session, but reads the same committed workspace.
    with TestClient(create_app(tmp_path / 'workspace.sqlite')) as restarted:
        saved = restarted.get('/api/plans/' + pid).json()
        assert saved['state'] == 'approved' and saved['revision'] == 4
        assert len(saved['events']) == 4
        assert restarted.get(f'/api/plans/{pid}/evidence').json()['event_chain_valid'] is True


def test_replaced_sources_block_stale_plan_changes_and_approval(client, plan, source):
    source['catalog_csv'] = source['catalog_csv'].replace('Pour-over kettle', 'Pour-over kettle updated')
    assert client.post('/api/datasets', json=source).status_code == 200
    refreshed = client.get('/api/plans/' + plan['id']).json()
    assert refreshed['source_is_current'] is False
    response = client.post(f"/api/plans/{plan['id']}/approve", json=review(plan))
    assert response.status_code == 409 and 'replaced' in response.json()['detail']
    assert client.post('/api/plans', json={'dataset_fingerprint': plan['dataset_fingerprint'], 'budget_cents': 20000}).status_code == 409


def test_failed_import_is_atomic_and_duplicate_import_is_idempotent(client, source):
    good = client.post('/api/datasets', json=source).json()
    assert client.post('/api/datasets', json=source).json()['unchanged'] is True
    bad = {**source, 'sales_csv': source['sales_csv'] + source['sales_csv'].splitlines()[1] + '\n'}
    assert client.post('/api/datasets', json=bad).status_code == 422
    assert client.get('/api/workspace').json()['dataset']['fingerprint'] == good['fingerprint']


def test_concurrent_approval_only_commits_once(client, plan, tmp_path):
    store = Store(tmp_path / 'workspace.sqlite')
    def approve(_):
        try:
            store.change_plan(plan['id'], 1, 'Reviewed synthetic purchasing proposal.', 'Synthetic buyer', approve=True)
            return 'ok'
        except DomainError as exc:
            return exc.status
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(approve, [0, 1]), key=str) == [409, 'ok']
    assert len(store.get_plan(plan['id'])['events']) == 2


def test_case_pack_budget_and_data_hold_cannot_be_bypassed(client, plan):
    quantities = {l['sku']: l['quantity'] for l in plan['lines']}
    for sku, value, message in [('FLD-01', 1, 'case-pack'), ('FLD-07', 12, 'blocked')]:
        q = {**quantities, sku: value}
        response = client.put(f"/api/plans/{plan['id']}/quantities", json={**review(plan), 'quantities': q})
        assert response.status_code == 422 and message in response.json()['detail']
    assert client.get('/api/plans/' + plan['id']).json()['revision'] == 1


def test_cross_origin_csrf_bad_host_and_oversized_body_are_refused(client):
    assert client.post('/api/datasets', json={}, headers={'origin': 'https://other.example'}).status_code == 403
    assert client.post('/api/datasets', json={}, headers={'x-nextlot-csrf': 'wrong'}).status_code == 403
    assert client.get('/api/workspace', headers={'host': 'evil.example'}).status_code == 400
    assert client.post('/api/datasets', content='x' * 4_000_001).status_code == 413
    assert client.get('/api/workspace').headers['cache-control'] == 'no-store'


def test_spreadsheet_formula_text_is_neutralized(client, source):
    source['catalog_csv'] = source['catalog_csv'].replace('Stoneware mug', '=HYPERLINK(example)')
    fingerprint = client.post('/api/datasets', json=source).json()['fingerprint']
    p = client.post('/api/plans', json={'dataset_fingerprint': fingerprint, 'budget_cents': 240000}).json()
    assert next(l for l in p['lines'] if l['sku'] == 'FLD-02')['quantity'] > 0
    assert client.post(f"/api/plans/{p['id']}/approve", json=review(p)).status_code == 200
    rows = list(csv.DictReader(io.StringIO(client.get(f"/api/plans/{p['id']}/purchase-proposal.csv").text)))
    assert next(r['product'] for r in rows if r['sku'] == 'FLD-02').startswith("'=")


def test_local_event_tampering_is_detected(client, plan, tmp_path):
    store = Store(tmp_path / 'workspace.sqlite')
    with store.connection(True) as db:
        row = db.execute('SELECT sequence,body FROM events WHERE plan_id=?', (plan['id'],)).fetchone()
        body = json.loads(row['body']); body['note'] = 'Changed without updating the hash'
        db.execute('UPDATE events SET body=? WHERE sequence=?', (json.dumps(body), row['sequence']))
    assert client.get(f"/api/plans/{plan['id']}/evidence").status_code == 409


def test_manual_supplier_minimum_and_all_in_cash_cap_remain_enforced(client, plan):
    zero = {l['sku']: 0 for l in plan['lines']}
    response = client.put(f"/api/plans/{plan['id']}/quantities", json={
        **review(plan), 'quantities': {**zero, 'FLD-05': 20}})
    assert response.status_code == 422 and 'supplier minimum' in response.json()['detail']
    maximum = {l['sku']: l['options'][-1]['quantity'] if l['eligible'] else 0 for l in plan['lines']}
    response = client.put(f"/api/plans/{plan['id']}/quantities", json={
        **review(plan), 'quantities': maximum})
    assert response.status_code == 422 and 'including freight' in response.json()['detail']
    assert client.get('/api/plans/' + plan['id']).json()['revision'] == 1


def test_unproven_solver_result_never_saves_a_draft(client, source, monkeypatch):
    from types import SimpleNamespace
    import nextlot.planning as planning
    fingerprint = client.post('/api/datasets', json=source).json()['fingerprint']
    monkeypatch.setattr(planning, 'milp', lambda *a, **k: SimpleNamespace(status=1, x=None))
    response = client.post('/api/plans', json={'dataset_fingerprint': fingerprint, 'budget_cents': 240000})
    assert response.status_code == 503 and 'No draft was saved' in response.json()['detail']
    assert client.get('/api/workspace').json()['plans'] == []
