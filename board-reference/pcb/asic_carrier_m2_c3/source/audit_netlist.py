"""Compare every connected schematic pin with the candidate PCB, independently of generator data."""
from pathlib import Path
import sys,json,xml.etree.ElementTree as E
import pcbnew as p
board=Path(sys.argv[1]);xml=Path(sys.argv[2]);out=Path(sys.argv[3])
b=p.LoadBoard(str(board));root=E.parse(xml).getroot();expected={}
for net in root.findall('./nets/net'):
 for node in net.findall('node'):expected[(node.get('ref'),node.get('pin'))]=net.get('name')
actual={}
for f in b.GetFootprints():
 for pad in f.Pads():
  if pad.GetNumber():actual[(f.GetReference(),pad.GetNumber())]=pad.GetNetname()
errors=[]
for key,name in expected.items():
 if name.startswith('unconnected-'):continue
 if actual.get(key)!=name:errors.append({'ref':key[0],'pin':key[1],'schematic':name,'pcb':actual.get(key)})
for key,name in actual.items():
 if name and not name.startswith('unconnected-') and expected.get(key)!=name:
  errors.append({'ref':key[0],'pin':key[1],'pcb':name,'schematic':expected.get(key)})
report={'board':str(board),'schematic_connected_pins':len(expected),'pcb_pads':len(actual),'mismatches':errors}
out.write_text(json.dumps(report,indent=2)+'\n');print('PASS' if not errors else 'FAIL',len(errors),'mismatches')
assert not errors
