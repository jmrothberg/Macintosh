#!/usr/bin/env python3
"""Serve only this app, never the parent ROM/disk directories."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from pathlib import Path
import argparse
parser = argparse.ArgumentParser()
parser.add_argument('--port', type=int, default=8088)
parser.add_argument('--bind', default='127.0.0.1')
a = parser.parse_args()
root = Path(__file__).resolve().parent
print(f'Open http://{a.bind}:{a.port} — Ctrl-C stops the server', flush=True)
ThreadingHTTPServer((a.bind, a.port), partial(SimpleHTTPRequestHandler, directory=str(root))).serve_forever()
