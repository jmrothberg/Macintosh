"""Check the generated socket map independently against the saved reference card."""
from pathlib import Path
import pcbnew as p
import csv,json,hashlib
r=Path(__file__).resolve().parents[1]
b=p.LoadBoard(str(r/'jmr_carrier_c3.kicad_pcb'))
card=p.LoadBoard(str(r/'sources/chipfoundry-card.kicad_pcb'))
cf={f.GetReference():f for f in card.GetFootprints()}
rows=list(csv.DictReader((r.parents[1]/'asic/tapeout/REV_A_PACKAGE_PINOUT.csv').open()))
expected={('65' if x['Pin']=='EP' else x['Pin']):x['Board_net'] for x in rows}
netmap={}
for pad in cf['U1'].Pads():
    pin=pad.GetNumber(); net=pad.GetNetname()
    if not pin or net.startswith('unconnected-'):continue
    netmap[net]=expected[pin]
socket=next(f for f in b.GetFootprints() if f.GetReference()=='U5')
actual={x.GetNumber():('' if x.GetNetname().startswith('unconnected-') else x.GetNetname()) for x in socket.Pads() if x.GetNumber()}
for pad in cf['J1'].Pads():
    if pad.GetNumber().isdigit():assert actual[pad.GetNumber()]==netmap.get(pad.GetNetname(),''),(pad.GetNumber(),actual[pad.GetNumber()])
assert actual['A1']==actual['A2']=='GND'
assert len(actual)==69
assert b.GetCopperLayerCount()==4
result={'socket_contacts_checked':69,'pad_to_net_reference_join':'PASS','copper_layers':4,'tracks_and_vias':len(list(b.GetTracks())),'zones':b.GetAreaCount(),'manufacturing_release':False,'retention_hardware':'TE 2199230-4 socket; Wurth 9774030243R H5; M2 x 3 screw; first-article fit check','reference_asic_pad_19':'NC; JMR CSV says GND; confirm delivered package/card'}
(r/'review/electrical-map-audit.json').write_text(json.dumps(result,indent=2))
(r/'review/reference-hashes.json').write_text(json.dumps({x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted((r/'sources').iterdir()) if x.is_file()},indent=2))
print(json.dumps(result,indent=2))
