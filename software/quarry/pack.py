#!/usr/bin/env python3
"""Pack the linked 68000 image into a standard MacBinary application for the 64K ROM.

CODE 0 matches the single-segment layout used by classic Mac linkers: 32 bytes
of application parameters, one jump-table entry, and a below-A5 area large
enough for QuickDraw's globals. CODE 1 has attribute 0x34 (resPurgeable |
resLocked | resPreload), matching Missile 2.3 and Font Mover so heap allocations
cannot relocate the executing segment.

Standard MENU resources (Apple ID 1 + File ID 256), About ALRT/DITL, and Finder
icon bundle resources (QURY/BNDL/FREF/ICN#) live in the resource fork just like
1984 Macintosh applications.
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ELF = ROOT / 'quarry.elf'
OUT = ROOT / 'Quarry.bin'

R_68K_32 = 1
R_68K_PC32 = 4
R_68K_PC16 = 5
R_68K_PC8 = 6
SHT_RELA = 4
SHT_SYMTAB = 2
SHT_NOBITS = 8
SHF_ALLOC = 2

def u16(b, o): return struct.unpack_from('>H', b, o)[0]
def u32(b, o): return struct.unpack_from('>I', b, o)[0]
def pstr(s):
    raw = s.encode('mac_roman') if isinstance(s, str) else bytes(s)
    return bytes([len(raw)]) + raw

def load_image(blob):
    if blob[:4] != b'\x7fELF' or blob[5] != 2:
        raise SystemExit('quarry.elf is not a big-endian ELF')
    shoff = u32(blob, 32)
    shentsize = u16(blob, 46)
    shnum = u16(blob, 48)
    sections = []
    for i in range(shnum):
        o = shoff + i * shentsize
        sections.append({
            'name': u32(blob, o), 'type': u32(blob, o + 4), 'flags': u32(blob, o + 8),
            'addr': u32(blob, o + 12), 'off': u32(blob, o + 16), 'size': u32(blob, o + 20),
            'link': u32(blob, o + 24), 'info': u32(blob, o + 28), 'entsize': u32(blob, o + 36),
        })
    image_end = 0
    for s in sections:
        if s['flags'] & SHF_ALLOC:
            image_end = max(image_end, s['addr'] + s['size'])
    if image_end == 0 or image_end > 200000:
        raise SystemExit('unexpected image size %s' % image_end)
    image = bytearray(image_end)
    for s in sections:
        if (s['flags'] & SHF_ALLOC) and s['type'] != SHT_NOBITS and s['size']:
            image[s['addr']:s['addr'] + s['size']] = blob[s['off']:s['off'] + s['size']]
    # Absolute addresses would be wrong once the ROM loads the segment elsewhere.
    for s in sections:
        if s['type'] != SHT_RELA or not s['size']:
            continue
        target = sections[s['info']]
        if not (target['flags'] & SHF_ALLOC):
            continue
        entsize = s['entsize'] or 12
        for n in range(s['size'] // entsize):
            ro = s['off'] + n * entsize
            r_off = u32(blob, ro)
            r_info = u32(blob, ro + 4)
            kind = r_info & 0xFF
            if kind == R_68K_32:
                raise SystemExit('absolute relocation at image+%s; the 68000 image must stay PC-relative' % r_off)
            if kind not in (0, R_68K_PC32, R_68K_PC16, R_68K_PC8):
                raise SystemExit('unexpected relocation type %s' % kind)
    return bytes(image)

def menu_resource(menu_id, enable_flags, title_bytes, items):
    """Build a standard 64K-ROM MENU resource (same binary layout as Missile 2.3)."""
    out = bytearray(struct.pack('>hhhhhI', menu_id, 0, 0, 0, 0, enable_flags & 0xFFFFFFFF))
    out += bytes([len(title_bytes)]) + title_bytes
    for text, key in items:
        tb = text.encode('mac_roman')
        out += bytes([len(tb)]) + tb + struct.pack('>BBBB', 0, ord(key) if key else 0, 0, 0)
    out += b'\x00'
    return bytes(out)

def about_ditl():
    items = []
    # Item 1: OK button at (84, 212, 104, 276)
    ok_raw = b'OK'
    items.append(struct.pack('>IhhhhBB', 0, 84, 212, 104, 276, 4, len(ok_raw)) + ok_raw)
    # Item 2: Static text at (10, 56, 78, 290)
    msg = b'Quarry 1.0 - Macintosh 512K\rWASD/Arrows walk, Space jump, Tab menu\rClick dig, Return place, C craft'
    st_pad = msg + (b'\x00' if (len(msg) & 1) else b'')
    items.append(struct.pack('>IhhhhBB', 0, 10, 56, 78, 290, 8 | 0x80, len(msg)) + st_pad)
    return struct.pack('>h', len(items) - 1) + b''.join(items)

def quarry_icon():
    """32x32 isometric 3D block & pickaxe Finder icon + solid mask (256 bytes)."""
    art = [
        "................................",
        "...............##...............",
        ".............######.............",
        "...........##########...........",
        ".........##############.........",
        ".......##################.......",
        ".....######..######..######.....",
        "...######......##......######...",
        "..#####........##........#####..",
        "..###..##......##......##..###..",
        "..##.....##....##....##.....##..",
        "..##.......##..##..##.......##..",
        "..##.#.......######.......#.##..",
        "..##...#.......##.......#...##..",
        "..##.#...#.....##.....#...#.##..",
        "..##.......#...##...#.......##..",
        "..##.#...#...#.####.#...#...##..",
        "..##...#.......##.......#...##..",
        "..##.#...#.....##.....#...#.##..",
        "..##.......#...##...#.......##..",
        "..##.#...#.....##.....#...#.##..",
        "..##...#.......##.......#...##..",
        "..###....#.....##.....#....###..",
        "...#####...#...##...#...#####...",
        ".....#####...#.##.#...#####.....",
        ".......#####...##...#####.......",
        ".........#####.##.#####.........",
        "...........##########...........",
        ".............######.............",
        "...............##...............",
        "................................",
        "................................",
    ]
    img = bytearray()
    msk = bytearray()
    for row in art:
        val = 0
        for i, ch in enumerate(row):
            if ch == '#':
                val |= (1 << (31 - i))
        img += struct.pack('>I', val)
        # Fill mask horizontally between leftmost and rightmost set pixel
        if '#' in row:
            l = row.index('#')
            r = row.rindex('#')
            mval = 0
            for i in range(l, r + 1):
                mval |= (1 << (31 - i))
        else:
            mval = 0
        msk += struct.pack('>I', mval)
    return bytes(img + msk)

def resource_fork(code0, code1):
    # CODE 0 is 0x20 (resPurgeable); CODE 1 is 0x34 (resPurgeable|resLocked|resPreload),
    # identical to Missile 2.3 and Font Mover so heap compaction never moves live code.
    # MENU 1 uses '@' placeholder swapped to 0x14 (Apple mark) just like Missile 2.3,
    # with item 2 '-' disabled (bit 2 cleared -> 0xFFFFFFFB).
    apple_menu = menu_resource(1, 0xFFFFFFFB, b'\x14', [
        ('About Quarry...', None),
        ('-', None),
    ])
    file_menu = menu_resource(256, 0xFFFFFFEF, b'File', [
        ('New World', 'N'),
        ('Save World', 'S'),
        ('Load World', 'L'),
        ('-', None),
        ('Quit', 'Q'),
    ])
    alrt_128 = struct.pack('>hhhhHH', 76, 104, 192, 408, 128, 0x4444)
    ditl_128 = about_ditl()
    icn_128 = quarry_icon()
    fref_128 = b'APPL\x00\x00\x00'
    bndl_128 = (
        b'QURY\x00\x00\x00\x01'
        b'ICN#\x00\x00\x00\x00\x00\x80'
        b'FREF\x00\x00\x00\x00\x00\x80'
    )
    ver_0 = pstr('Quarry 1.0 - 512K Macintosh')

    items = [
        (b'CODE', 0, b'', code0, 0x20),
        (b'CODE', 1, b'', code1, 0x34),
        (b'MENU', 1, b'', apple_menu, 0x00),
        (b'MENU', 256, b'', file_menu, 0x00),
        (b'ALRT', 128, b'', alrt_128, 0x00),
        (b'DITL', 128, b'', ditl_128, 0x00),
        (b'BNDL', 128, b'', bndl_128, 0x00),
        (b'FREF', 128, b'', fref_128, 0x20),
        (b'ICN#', 128, b'', icn_128, 0x20),
        (b'QURY', 0, b'', ver_0, 0x00),
    ]
    data = bytearray()
    built = []
    names = bytearray()
    for typ, rid, name, blob, attr in items:
        name_at = -1
        if name:
            name_at = len(names)
            names += bytes([len(name)]) + name
        built.append((typ, rid, name_at, len(data), attr))
        data += struct.pack('>I', len(blob)) + blob
        if len(data) & 1:
            data += b'\0'
    by_type = []
    index = {}
    for typ, rid, name_at, off, attr in built:
        if typ not in index:
            index[typ] = len(by_type)
            by_type.append((typ, []))
        by_type[index[typ]][1].append((rid, name_at, off, attr))
    type_off = 28
    ref_bytes = sum(len(refs) * 12 for _, refs in by_type)
    name_list = type_off + 2 + 8 * len(by_type) + ref_bytes
    mmap = bytearray(name_list) + names
    struct.pack_into('>H', mmap, 24, type_off)
    struct.pack_into('>H', mmap, 26, name_list)
    struct.pack_into('>H', mmap, type_off, len(by_type) - 1)
    ref_at = 2 + 8 * len(by_type)
    for i, (typ, refs) in enumerate(by_type):
        e = type_off + 2 + i * 8
        mmap[e:e + 4] = typ
        struct.pack_into('>H', mmap, e + 4, len(refs) - 1)
        struct.pack_into('>H', mmap, e + 6, ref_at)
        for rid, name_at, off, attr in refs:
            struct.pack_into('>h', mmap, type_off + ref_at, rid)
            struct.pack_into('>h', mmap, type_off + ref_at + 2, name_at)
            struct.pack_into('>I', mmap, type_off + ref_at + 4, (attr << 24) | (off & 0xFFFFFF))
            ref_at += 12
    header_data_off = 256
    fork = bytearray(header_data_off) + data
    map_off = len(fork)
    fork += mmap
    struct.pack_into('>I', fork, 0, header_data_off)
    struct.pack_into('>I', fork, 4, map_off)
    struct.pack_into('>I', fork, 8, len(data))
    struct.pack_into('>I', fork, 12, len(mmap))
    fork[map_off:map_off + 16] = fork[:16]
    return bytes(fork)

def macbinary(data, rsrc):
    name = b'Quarry'
    nb = bytearray(128)
    nb[1] = len(name)
    nb[2:2 + len(name)] = name
    nb[65:69] = b'APPL'
    nb[69:73] = b'QURY'
    # fHasBundle (0x2000) so Finder displays Quarry's custom ICN# 128 icon.
    nb[73] = 0x20
    struct.pack_into('>I', nb, 83, len(data))
    struct.pack_into('>I', nb, 87, len(rsrc))
    struct.pack_into('>I', nb, 91, 0xC0000000)
    struct.pack_into('>I', nb, 95, 0xC0000000)
    dpad = (len(data) + 127) // 128 * 128
    rpad = (len(rsrc) + 127) // 128 * 128
    return bytes(nb) + data.ljust(dpad, b'\0') + rsrc.ljust(rpad, b'\0')

def main():
    image = load_image(ELF.read_bytes())
    # below-A5 is 512 bytes: QuickDraw's 206-byte globals live at A5-4 downward.
    code0 = bytes.fromhex('00000028 00000200 00000008 00000020 0000 3F3C 0001 A9F0')
    code1 = b'\x00\x00\x00\x01' + image
    rsrc = resource_fork(code0, code1)
    OUT.write_bytes(macbinary(b'Quarry\r', rsrc))
    print('%s image %d bytes resource %d' % (OUT.name, len(image), len(rsrc)))

if __name__ == '__main__':
    sys.exit(main() or 0)
