#!/usr/bin/env python3
"""Collect two source-matched board bitstreams into a new, clearly named folder."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
ROOT=Path(__file__).resolve().parents[1]

def validate(run,board):
    run=Path(run).resolve();record=json.loads((run/'manifest.json').read_text())
    if record.get('board')!=board or not record.get('bitstream') or not record.get('implemented'):
        raise ValueError(f'{run}: expected a completed {board} bitstream build')
    if not (run/'build-success.txt').is_file():raise ValueError('Missing build success marker')
    for name,digest in record['sources'].items():
        source=(ROOT/name).resolve()
        if not source.is_relative_to(ROOT) or hashlib.sha256(source.read_bytes()).hexdigest()!=digest:
            raise ValueError('Build is stale: '+name)
    if hashlib.sha256((ROOT/'roms/Macintosh-128K-28BA61CE.rom').read_bytes()).hexdigest()!=record['rom_sha256']:
        raise ValueError('ROM changed since build')
    bit=run/('macintosh_a100t_experimental.bit' if board=='jmr' else 'macintosh_nexys_experimental.bit')
    if hashlib.sha256(bit.read_bytes()).hexdigest()!=record.get('bitstream_sha256'):
        raise ValueError('Bitstream hash does not match its build manifest')
    return run,bit,record

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--jmr',type=Path,required=True,help='Successful JMR bitstream run directory')
    p.add_argument('--nexys',type=Path,required=True,help='Successful Nexys bitstream run directory')
    p.add_argument('--output',type=Path,default=ROOT/'archive/non-trackball-rebuild',help='New output directory; never overwrites')
    args=p.parse_args()
    try:
        checked=[validate(args.jmr,'jmr'),validate(args.nexys,'nexys')]
        args.output.mkdir(parents=True,exist_ok=False)
        packaged={};sums=[]
        for run,bit,record in checked:
            board=record['board'];name='Macintosh-JMR-A100T-D3.bit' if board=='jmr' else 'Macintosh-Nexys-A7-100T.bit'
            shutil.copyfile(bit,args.output/name)
            packaged[name]={**record,'build_directory':str(run)}
            sums.append(record['bitstream_sha256']+'  '+name)
            for report in ['timing.rpt','drc-route.rpt','check-timing.rpt','cdc.rpt','utilization-route.rpt']:
                shutil.copyfile(run/report,args.output/(board+'-'+report))
        (args.output/'manifest.json').write_text(json.dumps(packaged,indent=2)+'\n')
        (args.output/'SHA256SUMS').write_text('\n'.join(sums)+'\n')
        (args.output/'README.txt').write_text('Macintosh 128K — two different physical boards\n\nMacintosh-JMR-A100T-D3.bit: repaired JMR D3 plug card on C3 carrier.\nMacintosh-Nexys-A7-100T.bit: Digilent Nexys A7-100T.\nDo not interchange these images. They contain the original ROM.\n\nBuilds passed routed timing and DRC for the source hashes in manifest.json.\nPhysical Macintosh operation still requires bench acceptance.\nUse temporary JTAG with dedicated media and preserve BASIC recovery.\nNo hardware was programmed by these build/package scripts.\n\nCopy installed disks to a mounted FAT32 card with scripts/copy_disks.py.\nNormal Macintosh Save persists inside those images.\nSee docs/FPGA_READINESS.md and hardware/programming/README.md in the source repository.\n')
        print(args.output.resolve())
    except (OSError,ValueError,KeyError) as error:p.exit(1,str(error)+'\n')
if __name__=='__main__':main()
