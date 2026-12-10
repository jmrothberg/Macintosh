"""Package the checked C2 prototype; never uploads or orders anything."""
from pathlib import Path
import json,hashlib,zipfile
r=Path(__file__).resolve().parents[1]
d=json.loads((r/'review/final-drc.json').read_text());assert not d['violations'] and not d['unconnected_items']
erc=json.loads((r/'review/final-erc.json').read_text());assert not any(s.get('violations') for s in erc.get('sheets',[]))
assert not json.loads((r/'review/netlist-parity.json').read_text())['mismatches']
assert len(list((r/'manufacturing/gerbers').glob('*.drl')))==2
files=[*r.glob('*.kicad_pcb'),*r.glob('*.kicad_sch'),r/'jmr_carrier_c2.kicad_pro',r/'fp-lib-table',r/'sym-lib-table',r/'README.md']
for folder in ['library','docs','manufacturing','review/final-views']:
 files += [p for p in (r/folder).rglob('*') if p.is_file() and p.suffix not in ['.log','.zip']]
files += [r/'review'/n for n in ['final-drc.json','final-erc.json','netlist-parity.json','manufacturer-pin-audit.json','electrical-map-audit.json','reference-hashes.json','routing-metrics.json','m2-pin-map.csv','status-led-audit.json','status-led-netlist.xml','fuse-switch-audit.json','stock-revision-audit.json','47k-substitution-audit.json','enterprise-logo-audit.txt']]
files += [r/'source'/n for n in ['components.json','selected-parts.json','brand_board.py','render_populated.py','status_leds_c2.py','add_status_leds.py','audit_status_leds.py','parts_c2.py','stock_substitutions.json','catalog_codes.json','audit_power_pins.py','audit_stock_revision.py','add_enterprise_logo.py']]
files += [r/'programming'/n for n in ['README.md','JLCPCB_PROGRAMMING_TEST.md','keyboard_usb.sv','keyboard_usb.lpf','tb_keyboard_usb.sv','build_usb.sh','keyboard_usb.bit','SHA256SUMS_USB','usb-timing.json','usb-simulation.log','usb-synthesis.log','usb-place-route.log']]
files += [p for p in (r/'sources').iterdir() if p.is_file()]
files += [r/'review/procurement'/n for n in ['catalog-identity-check.json','JLCPCB_EXACT_MPN_BOM.csv','STOCK_REVISION_QUOTE_HANDOFF.md','parts.csv']]
files += [r/'review/before-stock-revision/jmr_carrier_c2.kicad_pcb']
files=sorted(set(p for p in files if p.exists() and p.name != 'FILE_SHA256.json'))
manifest={str(p.relative_to(r)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
(r/'manufacturing/FILE_SHA256.json').write_text(json.dumps(manifest,indent=2)+'\n')
archive=r/'JMR_C2_JLCPCB_REVIEW.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,p.relative_to(r))
 z.write(r/'manufacturing/FILE_SHA256.json','manufacturing/FILE_SHA256.json')
with zipfile.ZipFile(r/'manufacturing/JMR_C2_GERBERS.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted((r/'manufacturing/gerbers').iterdir()):
  if p.suffix not in ['.pdf','.rpt']:z.write(p,p.name)
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 assert 'programming/keyboard.bit' not in z.namelist()
 for name,sha in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==sha,name
print('Verified',len(files),'files;',archive,';',archive.stat().st_size,'bytes')
