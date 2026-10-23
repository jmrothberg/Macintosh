"""Shared boot-disk selection for browser, RTL GUI and microSD staging."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def library():
    config = json.loads((ROOT / 'software/library.json').read_text())
    entries = list(config['disks'])
    games = ROOT / 'software/catalog-games.json'
    if games.exists():
        entries.extend(json.loads(games.read_text())['disks'])
    seen = set()
    for entry in entries:
        key = entry['id']
        if key in seen or not key or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in key):
            raise ValueError('Invalid or duplicate software ID: ' + key)
        seen.add(key)
        path = (ROOT / entry['image']).resolve()
        if not path.is_relative_to((ROOT / 'disks').resolve()) or path.suffix.lower() != '.dsk':
            raise ValueError('Library images must be .dsk files inside disks/')
    return config['default'], entries

def disk_path(key=None):
    default, entries = library()
    key = key or default
    for entry in entries:
        if entry['id'] == key:
            return (ROOT / entry['image']).resolve()
    raise ValueError('Unknown software disk: ' + key)

def installed_disks():
    return [entry for entry in library()[1] if disk_path(entry['id']).is_file()]
