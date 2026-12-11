import argparse
from pathlib import Path

import uvicorn

from .app import create_app

parser = argparse.ArgumentParser(description='Next Lot — loopback-only purchasing desk')
parser.add_argument('--port', type=int, default=8855)
parser.add_argument('--data', type=Path, default=Path('.nextlot/workspace.sqlite'))
args = parser.parse_args()
uvicorn.run(create_app(args.data), host='127.0.0.1', port=args.port, log_level='warning')
