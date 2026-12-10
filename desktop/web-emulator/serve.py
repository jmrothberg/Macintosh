#!/usr/bin/env python3
"""Serve the app and one explicit local ROM; never expose parent directories."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import io
import ipaddress
import json
import sys

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
sys.path.insert(0, str(PROJECT))
if (PROJECT / 'mac_software.py').exists():
    from mac_software import browser_disk_path, browser_disks, library
    from software.personalize_finder import personalize_disk
else:
    def library(): return '', []
    def browser_disks(): return []
    def browser_disk_path(key): raise ValueError('No local disk library')
DEFAULT_ROM = PROJECT / 'roms/Macintosh-128K-28BA61CE.rom'

class Handler(SimpleHTTPRequestHandler):
    def send_head(self):
        path = urlsplit(self.path).path
        if path == '/local-server.json':
            data = b'{"application":"jmr-macintosh"}'
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            return io.BytesIO(data)
        if path == '/local-default.rom' or path == '/local-library.json' or path.startswith('/local-disks/'):
            # The convenience endpoint is for this computer, even if the user
            # deliberately binds the static app to a LAN interface.
            if not ipaddress.ip_address(self.client_address[0]).is_loopback:
                self.send_error(404)
                return None
            content_type = 'application/octet-stream'
            try:
                if path == '/local-library.json':
                    default, _ = library()
                    entries = browser_disks()
                    urls = {e['id']: '/local-disks/' + e['id'] + '.dsk' for e in entries}
                    # nosave: boot disks whose loader breaks if the Save Games
                    # disk is inserted while the game is still loading.
                    disks = [{'id': e['id'], 'label': e['label'], 'programs': e.get('programs', []),
                              'boot': bool(e.get('boot')),
                              'nosave': bool(e.get('nosave')),
                              'companion': urls.get(e.get('companion'), ''),
                              'url': urls[e['id']]} for e in entries]
                    data = json.dumps({'default': default, 'disks': disks}).encode()
                    content_type = 'application/json'
                elif path == '/local-default.rom':
                    data = DEFAULT_ROM.read_bytes()
                    if len(data) != 65536:
                        raise ValueError('Local ROM must be 64 KiB')
                else:
                    key = path.removeprefix('/local-disks/').removesuffix('.dsk')
                    data = browser_disk_path(key).read_bytes()
                    # Finder personalization is 400K MFS only. 800K disks pass through.
                    if len(data) == 409600 and data[1024:1026] == bytes.fromhex('d2d7'):
                        data = personalize_disk(data)
                    elif len(data) != 819200:
                        raise ValueError('Expected a raw 400K or 800K disk')
            except (OSError, ValueError, KeyError):
                self.send_error(404, 'Local default unavailable; use the file picker')
                return None
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            return io.BytesIO(data)
        return super().send_head()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8088)
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--open', action='store_true', help='Open the emulator in the default browser')
    args = parser.parse_args()
    url = f'http://{args.bind}:{args.port}'
    try:
        server = ThreadingHTTPServer((args.bind, args.port), partial(Handler, directory=str(ROOT)))
    except OSError as error:
        if args.open:
            from urllib.request import urlopen
            try:
                with urlopen(url + '/local-server.json', timeout=2) as response:
                    existing = json.load(response)
                if existing.get('application') == 'jmr-macintosh':
                    import webbrowser
                    webbrowser.open(url)
                    print(f'Macintosh is already running: {url}', flush=True)
                    return
            except (OSError, ValueError):
                pass
        parser.exit(1, f'Cannot start local emulator: {error}. If it is already running, open {url}.\n')
    print(f'Open {url} — Ctrl-C stops the server', flush=True)
    if args.open:
        import threading, webbrowser
        threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    server.serve_forever()

if __name__ == '__main__':
    main()
