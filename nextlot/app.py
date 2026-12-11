import csv
import io
import secrets
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .data import parse_dataset
from .errors import DomainError
from .store import Store

ROOT = Path(__file__).resolve().parent.parent


class StrictBody(BaseModel):
    model_config = ConfigDict(extra='forbid')


class ImportBody(StrictBody):
    name: StrictStr
    as_of: StrictStr
    catalog_csv: StrictStr
    suppliers_csv: StrictStr
    sales_csv: StrictStr


class PlanBody(StrictBody):
    dataset_fingerprint: StrictStr
    budget_cents: StrictInt = Field(ge=0, le=10_000_000)
    review_days: StrictInt = Field(default=14, ge=7, le=28)
    percentile: StrictInt = Field(default=90, ge=50, le=99)


class ReviewBody(StrictBody):
    revision: StrictInt = Field(ge=1)
    note: StrictStr = Field(min_length=8, max_length=100)
    recorded_by: StrictStr = Field(min_length=1, max_length=100)


class ChangeBody(ReviewBody):
    quantities: dict[str, StrictInt]


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] in ['GET', 'HEAD']:
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            event = await receive()
            if event['type'] == 'http.disconnect':
                return
            body.extend(event.get('body', b''))
            if len(body) > 4_000_000:
                return await JSONResponse({'detail': 'Import exceeds the 4 MB request limit.'}, 413)(scope, receive, send)
            if not event.get('more_body', False):
                break
        sent = False

        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
            return await receive()
        return await self.app(scope, replay, send)


def safe_cell(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value


def create_app(filename):
    app = FastAPI(title='Next Lot', version=__version__)
    app.state.store = Store(filename)
    store = app.state.store
    sessions = {}
    app.add_middleware(BodyLimit)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', '[::1]', 'testserver'])

    @app.exception_handler(DomainError)
    async def domain_error(request, exc):
        return JSONResponse({'detail': exc.message}, exc.status)

    @app.middleware('http')
    async def protect(request: Request, call_next):
        if request.method not in ['GET', 'HEAD', 'OPTIONS']:
            origin = request.headers.get('origin')
            expected = f'{request.url.scheme}://{request.url.netloc}'
            if origin and origin != expected:
                return JSONResponse({'detail': 'Use this workspace from its own browser origin.'}, 403)
            sid = request.cookies.get('nextlot_csrf_session', '')
            token = request.headers.get('x-nextlot-csrf', '')
            if sid not in sessions or not secrets.compare_digest(token, sessions[sid]):
                return JSONResponse({'detail': 'Workspace session expired. Reload the page.'}, 403)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        if request.url.path.startswith('/api'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.get('/api/health')
    def health():
        return {'name': 'Next Lot', 'version': __version__, 'mode': 'local_single_user'}

    @app.get('/api/session')
    def session(request: Request, response: Response):
        sid = request.cookies.get('nextlot_csrf_session', '')
        if sid not in sessions:
            sid = secrets.token_urlsafe(32)
            if len(sessions) >= 256:
                sessions.pop(next(iter(sessions)))
            sessions[sid] = secrets.token_urlsafe(32)
        response.set_cookie('nextlot_csrf_session', sid, httponly=True, samesite='strict',
                            secure=request.url.scheme == 'https', path='/')
        return {'csrf': sessions[sid], 'mode': 'local_single_user'}

    @app.get('/api/workspace')
    def workspace():
        return {'dataset': store.overview(), 'plans': store.list_plans()}

    @app.get('/api/sample')
    def sample():
        return {'name': 'Fieldwork Supply · December buy', 'as_of': '2026-12-11',
                **{k + '_csv': (ROOT / 'fixtures' / (k + '.csv')).read_text()
                   for k in ['catalog', 'suppliers', 'sales']}}

    @app.post('/api/datasets')
    def import_data(body: ImportBody):
        return store.import_dataset(parse_dataset(body.model_dump()))

    @app.post('/api/plans', status_code=201)
    def create_plan(body: PlanBody):
        return store.create_plan(body.model_dump(exclude={'dataset_fingerprint'}), body.dataset_fingerprint)

    @app.get('/api/plans/{plan_id}')
    def get_plan(plan_id: str):
        return store.get_plan(plan_id)

    @app.put('/api/plans/{plan_id}/quantities')
    def change(plan_id: str, body: ChangeBody):
        return store.change_plan(plan_id, body.revision, body.note, body.recorded_by, body.quantities)

    @app.post('/api/plans/{plan_id}/approve')
    def approve(plan_id: str, body: ReviewBody):
        return store.change_plan(plan_id, body.revision, body.note, body.recorded_by, approve=True)

    @app.get('/api/plans/{plan_id}/evidence')
    def evidence(plan_id: str):
        return JSONResponse(store.verify_evidence(plan_id), headers={
            'Content-Disposition': f'attachment; filename="next-lot-{plan_id}-evidence.json"'})

    @app.get('/api/plans/{plan_id}/purchase-proposal.csv')
    def export(plan_id: str):
        plan = store.get_plan(plan_id)
        if plan['state'] != 'approved':
            raise DomainError('Approve this proposal before exporting purchasing quantities.', 409)
        out = io.StringIO(newline='')
        writer = csv.writer(out)
        writer.writerow(['proposal_id', 'supplier', 'sku', 'product', 'quantity', 'unit_cost_cents',
                         'merchandise_cents', 'supplier_freight_cents', 'expected_arrival',
                         'source_fingerprint', 'revision', 'status'])
        freight_seen = set()
        freight = {s['supplier_id']: s['freight_cents'] for s in plan['summary']['suppliers']}
        for line in plan['lines']:
            if line['quantity']:
                sid = line['supplier_id']
                charge = freight[sid] if sid not in freight_seen else 0
                freight_seen.add(sid)
                writer.writerow([plan_id, safe_cell(line['supplier_name']), safe_cell(line['sku']),
                                 safe_cell(line['name']), line['quantity'], line['unit_cost_cents'],
                                 line['quantity'] * line['unit_cost_cents'], charge, line['arrival_new'],
                                 plan['dataset_fingerprint'], plan['revision'], 'approved_proposal_not_sent'])
        return Response(out.getvalue(), media_type='text/csv', headers={
            'Content-Disposition': f'attachment; filename="next-lot-{plan_id}-purchase-proposal.csv"'})

    frontend = ROOT / 'frontend' / 'dist'
    if frontend.exists():
        app.mount('/', StaticFiles(directory=frontend, html=True), name='frontend')
    return app
