"""Pack the browser catalog using shared floppy sectors and independent LZMA blocks."""
import json
import re
import struct
import sys
import unicodedata
import lzma
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from mac_software import browser_disks, library
from software.personalize_finder import personalize_disk
from scripts.copy_disks import card_filename

def generate(out):
    out.mkdir(parents=True, exist_ok=True)
    disks = browser_disks()
    ids = [d['id'] for d in disks]
    home = ids.index(library()[0])
    save = next(i for i, d in enumerate(disks) if d['label'] == 'Save Games')
    unique = {}
    mapping = []
    labels = []
    records = []
    for d in disks:
        data = (root / d['image']).read_bytes()
        if len(data) == 409600:
            data = personalize_disk(data)
        label = d['label'].removesuffix(' BOOT') + (' - Boot' if d.get('boot') else '')
        labels.append(label)
        name = ''.join('\\%03o' % b for b in label.encode('mac_roman'))
        companion = ids.index(d['companion']) if d.get('companion') else (-1 if d.get('nosave') else save)
        filename = card_filename(d, ids[home], disks)
        source = json.dumps(Path(d["image"]).name)
        records.append('{"%s",%d,%d,%d,%d,"%s",%s}' % (name,len(mapping),len(data),bool(d.get('boot')),companion,filename,source))
        for i in range(0,len(data),512):
            sector = data[i:i+512]
            mapping.append(unique.setdefault(sector,len(unique)))
    raw = b''.join(unique)
    chunks = [lzma.compress(raw[i:i+131072], format=lzma.FORMAT_ALONE, filters=[dict(id=lzma.FILTER_LZMA1,dict_size=131072,preset=5)]) for i in range(0,len(raw),131072)]
    offsets = [0]
    for chunk in chunks:
        offsets.append(offsets[-1]+len(chunk))
    def put(name, data):
        p = out/name
        if not p.exists() or p.read_bytes()!=data:
            p.write_bytes(data)
    put('chunks.bin',b''.join(chunks))
    put('map.bin',struct.pack('<%dH'%len(mapping), *mapping))
    order = sorted(range(len(disks)),key=lambda i:(bool(disks[i].get('boot')),unicodedata.normalize('NFKD',labels[i]).casefold()))
    glyphs = json.loads((root/'desktop/web-emulator/assets/chicago-12.json').read_text())['glyphs']
    font = []
    for i in range(256):
        g=glyphs.get(bytes([i]).decode('mac_roman'),glyphs['?'])
        rows=[int(('0'*max(0,g['offset'])+bits).ljust(16,'0')[:16],2) for bits in g['rows']]
        font.append('{%d,{%s}}'%(g['advance'],','.join(map(str,rows))))
    header = ('static const Disk disks[]={'+',\n'.join(records)+'};\n'
        +'static constexpr int homeDisk=%d, saveDisk=%d, totalSectors=%d;\n'%(home,save,len(mapping))
        +'static const int menuOrder[]={'+','.join(map(str,order))+'};\n'
        +'static const unsigned offsets[]={'+','.join(map(str,offsets))+'};\n'
        +'static const Glyph font[]={'+',\n'.join(font)+'};\n')
    arrow=json.loads((root/'desktop/web-emulator/assets/mac-arrow.json').read_text())
    for key in ('data','mask'):
        header+='static const uint16_t arrow_'+key+'[]={'+','.join(map(str,arrow[key]))+'};\n'
    header+='static constexpr int arrowHotX=%d, arrowHotY=%d;\n'%(arrow['hotX'],arrow['hotY'])
    # Reuse the same ship pixels and About recognition patterns as the FPGA.
    rtl=(root/'a100t/rtl/board/mac_about_logo.vh').read_text()
    logo=[int(v,16) for v in re.findall(r"about_logo_row=190'h([0-9a-f]+)",rtl)]
    assert len(logo)==95
    art=b''.join((row << 2).to_bytes(24,'big') for row in logo)
    header+='static const unsigned char aboutLogo[]={'+','.join(map(str,art))+'};\n'
    sig=json.loads((root/'desktop/web-emulator/assets/finder-about-signature.json').read_text())
    for i,r in enumerate(sig['regions']):
        bits=r['bits']
        packed=[int(bits[j:j+8].ljust(8,'0'),2) for j in range(0,len(bits),8)]
        header+='static const unsigned char sig%d[]={%s};\n'%(i,','.join(map(str,packed)))
    ship=[]
    for y in range(12):
        row=0
        for x in range(26):
            samples=[(logo[sy]>>(189-sx))&1
                     for sy in range(2+y*68//12,2+(y+1)*68//12)
                     for sx in range(5+x*180//26,5+(x+1)*180//26)]
            row=(row<<1) | int(sum(samples)*5>=len(samples))
        ship.append(row)
    header+='static const unsigned shipIcon[]={'+','.join(map(str,ship))+'};\n'
    put('catalog.h',header.encode())
    # Round-trip every catalog image from the exact bytes used by the firmware.
    restored=b''.join(lzma.decompress(c, format=lzma.FORMAT_ALONE) for c in chunks)
    assert restored==raw
    for d,record in zip(disks,records):
        original=(root/d['image']).read_bytes()
        if len(original)==409600: original=personalize_disk(original)
        start=int(record.split(',')[1])
        assert b''.join(restored[s*512:(s+1)*512] for s in mapping[start:start+len(original)//512])==original
