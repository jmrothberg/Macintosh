#!/usr/bin/env python3
"""Reproduce the curated raw disks from checksum-pinned local source media.

Normal users use games/*.dsk directly. Source media stays under downloads/;
manifest.json records downloads and extraction. Existing differing output is
never overwritten, so saved game disks cannot be silently replaced.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from software.build_games import MFS,w16,w32,u16,u32

def finalize(source,label,target):
    volume=MFS(source)
    original={volume.name(e):(volume.fork(e),volume.fork(e,True)) for e in volume.entries}
    volume.remove(['DeskTop','Desktop'])
    for entry in volume.entries:
        entry[12:18]=bytes(6)
        flags=u16(entry,10)&~0x100
        if volume.name(entry) in ('System','Finder'):
            flags|=0x4000
        w16(entry,10,flags)
    result=bytearray(volume.finish(label))
    w32(result,1026,0x969102f1+int.from_bytes(hashlib.sha256(label.encode()).digest()[:3],'big'))
    result[-1024:]=result[1024:2048]
    check=MFS(result)
    for entry in check.entries:
        assert (check.fork(entry),check.fork(entry,True))==original[check.name(entry)]
    if target.exists() and target.read_bytes()!=result:
        raise FileExistsError(f'{target} differs; preserve saves and use a new output folder')
    target.write_bytes(result)
    return hashlib.sha256(result).hexdigest()

def build(output):
    manifest=json.loads((ROOT/'games/manifest.json').read_text())
    for name,expected in manifest['input_sha256'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
            raise ValueError('Source hash mismatch: '+name)
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    candidates=ROOT/'downloads/games/candidates'
    dc42=(candidates/'MouseStampede4amMacCrack.dc42').read_bytes()
    if u32(dc42,64)!=409600 or len(dc42)!=84+u32(dc42,64)+u32(dc42,68):
        raise ValueError('Unexpected DC42 geometry')
    arcade=MFS((ROOT/'disks/MacWrite-1.0-MacPaint-1.0.dsk').read_bytes())
    arcade.remove([arcade.name(e) for e in arcade.entries if arcade.name(e) not in ('System','Finder')])
    arcade.addbin(candidates/'daleks-0.3.bin')
    arcade.addbin(candidates/'stuntcopter-1.0.bin')
    rows=[
        ((candidates/'Through the Looking Glass.dsk').read_bytes(),'Alice & Amazing','01-Alice-and-Amazing.dsk'),
        ((candidates/'lode-runner.dsk').read_bytes(),'Lode Runner','02-Lode-Runner.dsk'),
        (dc42[84:84+409600],'Mouse Stampede','03-Mouse-Stampede.dsk'),
        (arcade.finish('Daleks & StuntCopter'),'Daleks & StuntCopter','04-Daleks-and-StuntCopter.dsk'),
        ((ROOT/'disks/library/games-128k.dsk').read_bytes(),'Missile & Orion','05-Missile-and-Orion.dsk')]
    expected={d['file']:d['sha256'] for d in manifest['disks']}
    for source,label,name in rows:
        digest=finalize(source,label,output/name)
        if digest!=expected[name]:raise ValueError('Rebuilt disk differs from validated manifest: '+name)
        print(name,digest)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'games')
    build(parser.parse_args().output)
