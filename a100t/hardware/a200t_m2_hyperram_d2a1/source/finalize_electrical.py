"""Apply independently reviewed NC terminations and align native pad net names."""
from pathlib import Path
import pcbnew as p,xml.etree.ElementTree as E,json
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d2.kicad_pcb'
b=p.LoadBoard(str(path));u=b.FindFootprintByReference('U1');removed=[]
nc=['E6','F6','F10','E10']
for pin in nc:
 pad=next(a for a in u.Pads() if a.GetNumber()==pin);pt=pad.GetPosition()
 for t in list(b.GetTracks()):
  if not isinstance(t,p.PCB_VIA) and t.GetLayer()==p.F_Cu and (t.GetStart()==pt or t.GetEnd()==pt):
   assert t.GetNetname()=='GND';b.Remove(t);removed.append(t)
 pad.SetNetCode(0)
# XML is exported from the current, electrically reviewed schematic.
expected={}
for net in E.parse(R/'review/card.net.xml').findall('.//nets/net'):
 name=net.attrib['name'];ni=b.FindNet(name)
 if ni is None:ni=p.NETINFO_ITEM(b,name);b.Add(ni)
 for n in net.findall('node'):expected[(n.attrib['ref'],n.attrib['pin'])]=name
for f in b.GetFootprints():
 for a in f.Pads():
  if not a.GetNumber():continue
  name=expected.get((f.GetReference(),a.GetNumber()))
  if name is not None:a.SetNet(b.FindNet(name))
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones())
pro=path.with_suffix('.kicad_pro');data=pro.read_bytes();p.SaveBoard(str(path),b);pro.write_bytes(data)
(R/'review/unused-transceiver-review.json').write_text(json.dumps(dict(source='AMD UG482 v1.9 Table 5-4 p223; visual record evidence/ug482-unused-223.png',all_transceivers_unused=True,refclk_pins_floating=nc,receiver_pins_grounded=['D9','C9','B10','A10','D11','C11','B8','A8'],transmitter_pins_floating=['D7','C7','B6','A6','D5','C5','B4','A4'],analog_supplies_and_RREF_grounded=True),indent=2)+'\n')
print('Applied GTP unused-quad pin treatment and exact schematic net names.')
