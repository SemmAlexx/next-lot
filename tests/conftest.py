from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nextlot.app import create_app
from nextlot.data import parse_dataset

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def source():
    return {'name': 'Original synthetic fixtures', 'as_of': '2026-12-11',
            **{k + '_csv': (ROOT / 'fixtures' / (k + '.csv')).read_text()
               for k in ['catalog', 'suppliers', 'sales']}}


@pytest.fixture
def dataset(source):
    return parse_dataset(source)


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'workspace.sqlite')) as c:
        session = c.get('/api/session').json()
        c.headers['x-nextlot-csrf'] = session['csrf']
        yield c


@pytest.fixture
def plan(client, source):
    r = client.post('/api/datasets', json=source)
    assert r.status_code == 200, r.text
    r = client.post('/api/plans', json={'dataset_fingerprint': r.json()['fingerprint'],
                                      'budget_cents': 240000, 'review_days': 14, 'percentile': 90})
    assert r.status_code == 201, r.text
    return r.json()
