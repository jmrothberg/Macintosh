#!/usr/bin/env python3
"""Decode a 400K Macintosh MOOF flux image to the raw 409,600 bytes convert_disk.py wants.

Why this exists: convert_disk.py refuses .moof on purpose (flux needs decoding first).
This script is that decoder. It only handles the easy case: a single-sided 400K GCR
disk whose sectors are all standard (which is what cracked/archived game disks are).
Copy-protected disks with weird tracks will simply fail checksums and be reported.

Pipeline (convert_disk.py stays the final validator and never gets modified):

    python3 conversion-tools/moof_to_dsk.py INPUT.moof /tmp/out.raw
    python3 conversion-tools/convert_disk.py /tmp/out.raw disks/NAME.dsk

MOOF layout (Applesauce MOOF spec 1.0): 12-byte header, then chunks.
TRKS holds 160 TRK entries (uint16 start block, uint16 block count, uint32 bit count)
at file offset 256. Track bits start at start_block*512, MSB-first, and form a loop
of exactly one revolution. NOTE: the stored bytes hold ceil(bit_count/8)*8 bits; the
stream is the full byte string and the trailing 0-7 pad bits are simply skipped by
treating bit_count as the loop length (right-shifting the stream instead garbles it).

Mac GCR sector format (per MAME's flopimg.cpp, extract_sectors_from_track_mac_gcr6):
address field: D5 AA 96, 5 table-encoded nibbles (track low 6, sector, side, fmt,
xor checksum), DE AA. Data field: D5 AA AD, one sector-number cell, then 699 cells
holding 175 x (4 cells -> 3 bytes) with the last group short (524 bytes = 12 tag +
512 data), then 4 checksum cells and DE AA. The 3 decoded bytes per group are
unscrambled with a chained add-with-carry over three running accumulators.
"""
import struct
import sys
from pathlib import Path

RAW_SIZE = 409600

# Sony/Mac 6-of-8 GCR table: 64 disk byte values that have no adjacent zero bits.
GCR6_FW = bytes([
    0x96,0x97,0x9A,0x9B,0x9D,0x9E,0x9F,0xA6,0xA7,0xAB,0xAC,0xAD,0xAE,0xAF,0xB2,0xB3,
    0xB4,0xB5,0xB6,0xB7,0xB9,0xBA,0xBB,0xBC,0xBD,0xBE,0xBF,0xCB,0xCD,0xCE,0xCF,0xD3,
    0xD6,0xD7,0xD9,0xDA,0xDB,0xDC,0xDD,0xDE,0xDF,0xE5,0xE6,0xE7,0xE9,0xEA,0xEB,0xEC,
    0xED,0xEE,0xEF,0xF2,0xF3,0xF4,0xF5,0xF6,0xF7,0xF9,0xFA,0xFB,0xFC,0xFD,0xFE,0xFF])
GCR6_BW = {b: i for i, b in enumerate(GCR6_FW)}

SECTORS_PER_ZONE = (12, 11, 10, 9, 8)   # tracks 0-15, 16-31, 32-47, 48-63, 64-79


def load_tracks(data):
    """Return list of (bits_int, total_bits, loop_bits) for the 80 side-0 tracks.

    bits_int holds total_bits (= whole bytes); loop_bits is the revolution length
    used for wraparound (the true bit count, dropping the 0-7 tail pad bits).
    """
    if data[:4] != b'MOOF':
        raise ValueError('not a MOOF file')
    off = 12                                    # skip 12-byte header (magic + crc)
    info = tmap = trks = None
    while off + 8 <= len(data):
        cid, size = data[off:off+4], struct.unpack_from('<I', data, off + 4)[0]
        payload = off + 8
        if cid == b'INFO':
            info = data[payload:payload+size]
        elif cid == b'TMAP':
            tmap = data[payload:payload+size]
        elif cid == b'TRKS':
            trks = (payload, size)
        off = payload + size
    if info is None or tmap is None or trks is None:
        raise ValueError('MOOF is missing INFO/TMAP/TRKS chunks')
    if info[1] != 1:
        raise ValueError(f'disk type {info[1]} is not 1 (SSDD GCR 400K)')
    base, _ = trks
    tracks = []
    for track in range(80):
        idx = tmap[track * 2]                   # side 0 entry; 0xFF = blank
        if idx == 0xFF:
            tracks.append(None)
            continue
        start_block, _blocks, bit_count = struct.unpack_from('<HHI', data, base + idx * 8)
        nbytes = (bit_count + 7) // 8
        raw = data[start_block * 512 : start_block * 512 + nbytes]
        tracks.append((int.from_bytes(raw, 'big'), nbytes * 8, bit_count))
    return tracks


def cell(bits, total, loop, pos):
    """One byte (8 stream bits) starting at pos, wrapping at the loop length."""
    pos %= loop
    if pos + 8 <= loop:
        return (bits >> (total - 8 - pos)) & 0xFF
    # straddles the loop end: high bits from [pos, loop), low bits from the head
    first = loop - pos
    hi = (bits >> (total - loop)) & ((1 << first) - 1)
    lo = (bits >> (total - (8 - first))) & 0xFF
    return ((hi << (8 - first)) | lo) & 0xFF


def find_prologues(bits, total, loop, pat24):
    """Bit positions of a 24-bit pattern (D5AA96 / D5AAAD); the match may straddle
    the loop end, so the scan buffer is the loop plus its first 24 bits repeated."""
    head = bits >> (total - loop)                     # the loop alone, as a loop-bit int
    cyc = (head << 24) | (head >> (loop - 24))        # loop + its first 24 bits again
    pad = (8 - (loop + 24) % 8) % 8                   # left-align so string bit == stream bit
    raw = (cyc << pad).to_bytes((loop + 24 + 7) // 8, 'big')
    hits = []
    for shift in range(8):
        needle = (pat24 << (8 - shift)) & 0xFFFFFFFF
        mask = (0xFFFFFF << (8 - shift)) & 0xFFFFFFFF
        for i in range(len(raw) - 3):
            if (int.from_bytes(raw[i:i+4], 'big') & mask) == needle:
                pos = i * 8 + shift
                if pos < loop:
                    hits.append(pos)
    return sorted(hits)


def decode_data_field(bits, total, loop, pos):
    """Decode one data field starting 3 bytes after its D5 AA AD prologue.

    Returns (sector, tag12+data512, checksum_ok) or None if the cells are not GCR.
    """
    sector = GCR6_BW.get(cell(bits, total, loop, pos))
    if sector is None:
        return None
    pos += 8
    ca = cb = cc = 0                            # add-with-carry accumulators
    out = bytearray()
    for i in range(175):
        e0 = GCR6_BW.get(cell(bits, total, loop, pos), -1)
        e1 = GCR6_BW.get(cell(bits, total, loop, pos + 8), -1)
        e2 = GCR6_BW.get(cell(bits, total, loop, pos + 16), -1)
        # last group has only 3 cells on disk; the 4th decodes as 0 (0x96)
        e3 = GCR6_BW.get(cell(bits, total, loop, pos + 24), -1) if i < 174 else 0
        if -1 in (e0, e1, e2, e3):
            return None
        va = ((e0 << 2) & 0xC0) | e1
        vb = ((e0 << 4) & 0xC0) | e2
        vc = ((e0 << 6) & 0xC0) | e3
        pos += 32 if i < 174 else 24
        cc = ((cc << 1) | (cc >> 7)) & 0xFF     # rotate the third accumulator
        va ^= cc
        suma = ca + va + (cc & 1)
        ca = suma & 0xFF
        vb ^= ca
        sumb = cb + vb + (suma >> 8)
        cb = sumb & 0xFF
        vc ^= cb
        out += bytes((va, vb))
        if i != 174:
            cc = (cc + vc + (sumb >> 8)) & 0xFF
            out.append(vc)
    # 4 checksum cells must reproduce the three accumulators
    h = [GCR6_BW.get(cell(bits, total, loop, pos + k * 8), -1) for k in range(4)]
    ok = False
    if -1 not in h:
        va = ((h[0] << 2) & 0xC0) | h[1]
        vb = ((h[0] << 4) & 0xC0) | h[2]
        vc = ((h[0] << 6) & 0xC0) | h[3]
        ok = (va, vb, vc) == (ca, cb, cc)
    return sector, bytes(out), ok


def decode_track(trk):
    """Return {sector: 524-byte payload} for one track; checksum failures dropped.

    Sectors are numbered by their ADDRESS field, not by the data field's spare
    byte: real disks exist where the spare byte lies (the address field's xor
    checksum is the trustworthy label). Each data field is paired with the
    nearest address field before it (wrapping at the loop end).
    """
    bits, total, loop = trk
    addrs = []                                  # (bit pos, sector), checksum-valid only
    for pos in find_prologues(bits, total, loop, 0xD5AA96):
        v = [GCR6_BW.get(cell(bits, total, loop, pos + 24 + k*8), -1) for k in range(5)]
        if -1 in v:
            continue
        tr, se, si, fmt, chk = v
        if chk == (tr ^ se ^ si ^ fmt):
            addrs.append((pos, se))
    dpros = find_prologues(bits, total, loop, 0xD5AAAD)
    sectors = {}                                # sector -> (payload, checksum_ok)
    for idx, (apos, se) in enumerate(addrs):
        # window ends at the next address field; the last one wraps to the first
        nxt = addrs[(idx + 1) % len(addrs)][0] + (loop if idx + 1 == len(addrs) else 0)
        for dpos in dpros:
            # dpos must come after apos and before the next address field (circularly)
            if not 0 < (dpos - apos) % loop < (nxt - apos) % loop:
                continue
            got = decode_data_field(bits, total, loop, dpos + 24)
            if got is None:
                continue
            _spare, payload, ok = got
            # prefer checksum-valid; on ties keep the first copy found
            if se not in sectors or (ok and not sectors[se][1]):
                sectors[se] = (payload, ok)
    return {se: payload for se, (payload, _ok) in sectors.items()}


def convert(path):
    """Read a MOOF file and return the raw 409,600 bytes (see convert_bytes)."""
    return convert_bytes(Path(path).read_bytes())


def convert_bytes(data):
    """Return the raw 409,600 bytes, or raise ValueError saying why not."""
    image = bytearray(RAW_SIZE)
    decoded = missing = 0
    for track, trk in enumerate(load_tracks(data)):
        zone = track // 16
        count = SECTORS_PER_ZONE[zone]
        base = sum(16 * SECTORS_PER_ZONE[z] for z in range(zone)) + (track - 16 * zone) * count
        if trk is None:
            missing += count
            continue
        sectors = decode_track(trk)
        for sector in range(count):
            if sector in sectors:
                payload = sectors[sector]
                image[(base + sector) * 512 : (base + sector + 1) * 512] = payload[12:524]
                decoded += 1
            else:
                missing += 1
    if missing:
        raise ValueError(f'{missing} of 800 sectors failed checksum/decode; '
                         'this disk is not a plain standard 400K disk')
    if decoded != 800:
        raise ValueError(f'expected 800 sectors, decoded {decoded}')
    return bytes(image)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__.splitlines()[0] + '\nusage: moof_to_dsk.py INPUT.moof OUTPUT.raw')
    raw = convert(sys.argv[1])
    out = Path(sys.argv[2])
    with out.open('xb') as fh:                  # never overwrite, same rule as convert_disk.py
        fh.write(raw)
    print(f'{out}: {len(raw)} bytes decoded from MOOF; run convert_disk.py on it next')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f'Cannot convert: {error}')
