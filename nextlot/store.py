"""Versioned local workspace. All state transitions commit atomically."""
import copy
import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .data import canonical, quality, series_for, text
from .errors import DomainError
from .planning import build_plan, summarize


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


class Store:
    def __init__(self, filename):
        self.filename = str(filename)
        Path(filename).parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript('''
              PRAGMA journal_mode=WAL;
              CREATE TABLE IF NOT EXISTS datasets (
                fingerprint TEXT PRIMARY KEY, body TEXT NOT NULL, created_at TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS plans (
                id TEXT PRIMARY KEY, body TEXT NOT NULL, revision INTEGER NOT NULL,
                state TEXT NOT NULL, created_at TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT, plan_id TEXT NOT NULL,
                body TEXT NOT NULL, hash TEXT NOT NULL, previous_hash TEXT NOT NULL,
                FOREIGN KEY(plan_id) REFERENCES plans(id));
            ''')

    @contextmanager
    def connection(self, write=False):
        db = sqlite3.connect(self.filename, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        if write:
            db.execute('BEGIN IMMEDIATE')
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _current(self, db):
        row = db.execute("SELECT d.body FROM datasets d JOIN metadata m ON d.fingerprint=m.value WHERE m.key='current_dataset'").fetchone()
        return json.loads(row['body']) if row else None

    def current(self):
        with self.connection() as db:
            return self._current(db)

    def import_dataset(self, data):
        with self.connection(True) as db:
            old = self._current(db)
            created = now()
            db.execute('INSERT OR IGNORE INTO datasets VALUES (?,?,?)',
                       (data['fingerprint'], canonical({**data, 'imported_at': created}), created))
            db.execute("INSERT INTO metadata VALUES ('current_dataset', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (data['fingerprint'],))
            return {'fingerprint': data['fingerprint'],
                    'unchanged': bool(old and old['fingerprint'] == data['fingerprint'])}

    def overview(self):
        data = self.current()
        if not data:
            return None
        return {'name': data['name'], 'fingerprint': data['fingerprint'], 'as_of': data['as_of'],
                'imported_at': data['imported_at'], 'sales_rows': len(data['sales']),
                'suppliers': data['suppliers'],
                'catalog': [{**i, 'quality': quality(series_for(data, i['sku'])),
                             'history': series_for(data, i['sku'])} for i in data['catalog']]}

    def list_plans(self):
        with self.connection() as db:
            rows = db.execute('SELECT id,body FROM plans ORDER BY created_at DESC,id DESC').fetchall()
            return [{k: json.loads(row['body'])[k] for k in
                     ['id', 'created_at', 'state', 'revision', 'dataset_name', 'dataset_fingerprint',
                      'summary', 'parameters', 'as_of']} for row in rows]

    def _plan(self, db, plan_id):
        row = db.execute('SELECT body FROM plans WHERE id=?', (plan_id,)).fetchone()
        if not row:
            raise DomainError('Plan not found.', 404)
        return json.loads(row['body'])

    def _event(self, db, plan, action, note, details=None, recorded_by='Local buyer'):
        prev = db.execute('SELECT hash FROM events WHERE plan_id=? ORDER BY sequence DESC LIMIT 1', (plan['id'],)).fetchone()
        previous = prev['hash'] if prev else '0' * 64
        event = {'plan_id': plan['id'], 'revision': plan['revision'], 'action': action,
                 'note': note, 'recorded_by': recorded_by, 'at': now(), 'details': details or {}}
        digest = hashlib.sha256((previous + canonical(event)).encode()).hexdigest()
        db.execute('INSERT INTO events(plan_id,body,hash,previous_hash) VALUES (?,?,?,?)',
                   (plan['id'], canonical(event), digest, previous))

    def get_plan(self, plan_id):
        with self.connection() as db:
            plan = self._plan(db, plan_id)
            current = self._current(db)
            events = db.execute('SELECT body,hash,previous_hash FROM events WHERE plan_id=? ORDER BY sequence', (plan_id,)).fetchall()
            plan['source_is_current'] = bool(current and current['fingerprint'] == plan['dataset_fingerprint'])
            plan['events'] = [{**json.loads(e['body']), 'hash': e['hash'], 'previous_hash': e['previous_hash']} for e in events]
            plan['snapshot_sha256'] = hashlib.sha256(canonical(self._plan(db, plan_id)).encode()).hexdigest()
            return plan

    def create_plan(self, values, expected_fingerprint):
        data = self.current()
        if not data:
            raise DomainError('Import source files before planning.', 409)
        if data['fingerprint'] != expected_fingerprint:
            raise DomainError('Source inputs changed. Reload the workspace before planning.', 409)
        plan = build_plan(data, values)
        plan.update({'id': 'NL-' + uuid.uuid4().hex[:8].upper(), 'created_at': now()})
        with self.connection(True) as db:
            if self._current(db)['fingerprint'] != expected_fingerprint:
                raise DomainError('Source inputs changed during calculation. No draft was saved.', 409)
            db.execute('INSERT INTO plans VALUES (?,?,?,?,?)',
                       (plan['id'], canonical(plan), 1, 'draft', plan['created_at']))
            self._event(db, plan, 'created', 'Solver proposal saved against the normalized source fingerprint.')
        return self.get_plan(plan['id'])

    def change_plan(self, plan_id, revision, note, recorded_by, quantities=None, approve=False):
        note = text(note, 'Review note')
        if len(note) < 8:
            raise DomainError('Add a meaningful review note of at least 8 characters.')
        author = text(recorded_by, 'Recorded by')
        with self.connection(True) as db:
            plan = self._plan(db, plan_id)
            if plan['revision'] != revision:
                raise DomainError('This plan changed in another view. Reload before reviewing.', 409)
            if plan['state'] != 'draft':
                raise DomainError('Approved proposals are immutable. Build a new draft for further changes.', 409)
            current = self._current(db)
            if not current or current['fingerprint'] != plan['dataset_fingerprint']:
                raise DomainError('Source inputs have been replaced. Build a new draft before changing or approving quantities.', 409)
            before = {line['sku']: line['quantity'] for line in plan['lines']}
            if quantities is not None:
                lines = copy.deepcopy(plan['lines'])
                plan['summary'] = summarize(lines, plan['suppliers'], quantities, plan['parameters'])
                plan['lines'] = lines
                if before == quantities:
                    raise DomainError('No quantities changed. Adjust a case-pack quantity before saving.')
            if approve:
                if plan['summary']['units'] == 0:
                    raise DomainError('There are no purchase quantities to approve.')
                plan.update({'state': 'approved', 'approved_at': now(), 'recorded_by': author,
                             'approval_note': note})
            plan['revision'] += 1
            # Quantities remain the recorded choice after an override; no false optimality claim.
            if quantities is not None:
                plan['reviewed_override'] = True
            db.execute('UPDATE plans SET body=?,revision=?,state=? WHERE id=?',
                       (canonical(plan), plan['revision'], plan['state'], plan_id))
            self._event(db, plan, 'approved' if approve else 'quantities_changed', note,
                        {'before': before, 'after': {l['sku']: l['quantity'] for l in plan['lines']}}, author)
        return self.get_plan(plan_id)

    def verify_evidence(self, plan_id):
        plan = self.get_plan(plan_id)
        previous = '0' * 64
        for event in plan['events']:
            body = {k: v for k, v in event.items() if k not in ['hash', 'previous_hash']}
            expected = hashlib.sha256((previous + canonical(body)).encode()).hexdigest()
            if event['previous_hash'] != previous or event['hash'] != expected:
                raise DomainError('Local event history failed its integrity check.', 409)
            previous = event['hash']
        return {**plan, 'event_chain_valid': True,
                'integrity_boundary': 'Hashes detect inconsistent exported records; a local database owner can rewrite both records and hashes.'}
