"""Record installed runtime licenses without copying dependency binaries."""
import importlib.metadata as metadata
import json
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parent.parent
seen = set()
runtime = []
notices = ['Next Lot — third-party notices',
           'Original Next Lot code/fixtures are MIT. Dependencies retain their own terms.',
           'No Python dependency binaries, virtual environments or node_modules are in the source archive.',
           'The public browser build includes the following production JavaScript packages.']


def visit(name):
    name = canonicalize_name(name)
    if name in seen:
        return
    seen.add(name)
    dist = metadata.distribution(name)
    info = dist.metadata
    expression = info.get('License-Expression') or (info.get('License') or 'See upstream notices').splitlines()[0][:160]
    runtime.append({'name': info['Name'], 'version': dist.version, 'license': expression})
    texts = []
    for file in dist.files or []:
        # Metadata license paths, not arbitrary package source or machine paths.
        if '.dist-info/' in str(file) and ('license' in str(file).lower() or 'copying' in str(file).lower()) and not str(file).endswith('.py'):
            path = dist.locate_file(file)
            if path.is_file():
                texts.append(path.read_text(errors='replace'))
    if not texts and info.get('License'):
        texts.append(info['License'])
    notices.extend(['\n' + '=' * 60, f'Python runtime: {info["Name"]} {dist.version}', *texts])
    for item in dist.requires or []:
        req = Requirement(item)
        if req.marker is None or req.marker.evaluate({'extra': ''}):
            visit(req.name)


for name in ['fastapi', 'uvicorn', 'numpy', 'scipy']:
    visit(name)

lock = json.loads((ROOT / 'frontend/package-lock.json').read_text())
node = []
for key, package in lock['packages'].items():
    if not key or package.get('dev'):
        continue
    package_path = ROOT / 'frontend' / key
    name = key.split('node_modules/')[-1]
    node.append({'name': name, 'version': package['version'], 'license': package.get('license', 'See upstream notices')})
    license_files = [p for p in package_path.iterdir() if p.is_file() and p.name.lower().startswith(('license', 'copying'))]
    notices.extend(['\n' + '=' * 60, f'Browser production: {name} {package["version"]}',
                    *[p.read_text(errors='replace') for p in license_files]])

(ROOT / 'docs/DEPENDENCY_INVENTORY.json').write_text(json.dumps({'pythonRuntime': sorted(runtime, key=lambda r: r['name'].lower()), 'browserProduction': node}, indent=2) + '\n')
(ROOT / 'THIRD_PARTY_NOTICES.txt').write_text('\n\n'.join(notices) + '\n')
print(f'Recorded {len(runtime)} Python runtime and {len(node)} browser production packages with notices.')
