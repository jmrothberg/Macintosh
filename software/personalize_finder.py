"""Personalize the browser's Finder 1.0 About box without changing master media.

Only the pinned original Finder resource fork is supported. Two inline Pascal
strings and their drawing positions are replaced in the same CODE allocation;
one PC-relative reference follows the relocated second string. The existing
About window is enlarged to fit the browser logo between the text lines. All other forks
and machine instructions remain unchanged. Original Apple provenance is retained
in THIRD_PARTY.md; this display customization does not change software ownership.
"""
import hashlib
import struct
from software.build_games import MFS, u16

FINDER_SHA256 = '80ba28a5e01121e7bc2e06b8cab8a7723618bb664b44d08daad819e7545aa767'
TITLE = "JMR's Macintosh Finder"
COPYRIGHT = '(c) 1984 JMR Enterprises'


def personalize_disk(data):
    # A directory the MFS reader rejects is left unchanged. Raising here used
    # to drop the browser's disk response, so the page stopped at "Failed to fetch".
    try:
        volume = MFS(data)
    except AssertionError:
        return data
    entry = next((e for e in volume.entries if volume.name(e) == 'Finder'), None)
    if entry is None:
        return data
    original = volume.fork(entry, True)
    if hashlib.sha256(original).hexdigest() != FINDER_SHA256:
        return data  # Never patch unknown versions or user-customized Finder.
    fork = bytearray(original)
    assert fork[35544:35548] == bytes.fromhex('47faffac')
    assert fork[35416:35462] == b'\x2dThe Macintosh Finder, Version 1.0 (18 Jan 84)'
    assert fork[35466:35488] == b'\x15\xa91984 Apple Computer '
    # Reuse the existing 76-byte inline-data area; leave the code at35488 fixed.
    # Enlarge the existing About window to leave room for the supplied logo.
    assert fork[35404:35412] == bytes.fromhex('00330047009901b9')
    struct.pack_into('>H', fork, 35408, 221)
    fork[35412:35488] = bytes(76)
    for offset, y, x, text in [(35412, 28, 100, TITLE), (35454, 154, 95, COPYRIGHT)]:
        encoded = text.encode('mac_roman')
        record = struct.pack('>HHB', y, x, len(encoded)) + encoded
        fork[offset:offset + len(record)] = record
    struct.pack_into('>h', fork, 35546, 35454 - 35546)
    assert len(fork) == len(original)
    output = bytearray(data)
    for n, block in enumerate(volume.chain(u16(entry, 32))):
        chunk = fork[n * volume.bs:(n + 1) * volume.bs]
        offset = volume.base + (block - 2) * volume.bs
        output[offset:offset + len(chunk)] = chunk
    return bytes(output)
