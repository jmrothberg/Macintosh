"""One-shot memory layout ECO, before final routing. Native board is authoritative."""
from pathlib import Path
import pcbnew as p,json
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d1.kicad_pcb';b=p.LoadBoard(str(path));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));parts=json.loads((R/'source/components.json').read_text());by={c['ref']:c for c in parts}
for ref,pos in [('R16',(24.4,21.5)),('R17',(24.4,20.5))]:b.FindFootprintByReference(ref).SetPosition(v(*pos))
for pad in b.FindFootprintByReference('U6').Pads():
 pad.SetSize(v(.35,.35));pad.SetLocalSolderMaskMargin(mm(.075))
for ref,val,pos,base in [('C57','100n',(38.7,26),'C7'),('C58','10u',(38.7,23),'C1'),('C59','10u',(38.7,29),'C1')]:
 assert ref not in by
 fp='C_0402_1005Metric' if val=='100n' else 'C_0603_1608Metric'
 f=p.FootprintLoad('/usr/share/kicad/footprints/Capacitor_SMD.pretty',fp);f.SetReference(ref);f.SetValue(val);f.SetPosition(v(*pos));f.SetFPID(p.LIB_ID('Card',ref+'_D1'));b.Add(f)
 for a in f.Pads():a.SetNet(b.FindNet('HR_1V8' if a.GetNumber()=='1' else 'GND'))
 c=dict(by[base]);c.update(ref=ref,value=val,xy=pos,side='F',angle=0,footprint='Card:'+ref+'_D1',pins={'1':'HR_1V8','2':'GND'},section='decoupling');parts.append(c);by[ref]=c
 f.Reference().SetLayer(p.F_Fab);f.Reference().SetTextSize(v(.6,.6));f.Value().SetVisible(False)
# Dedicated broad 1.8 V memory island; higher priority removes copper from the 3.3 V plane.
z=p.ZONE(b);z.SetLayer(p.In4_Cu);z.SetNet(b.FindNet('HR_1V8'));z.SetAssignedPriority(2);z.SetLocalClearance(mm(.3));z.SetPadConnection(p.ZONE_CONNECTION_FULL);z.SetMinThickness(mm(.1));o=z.Outline();o.NewOutline()
for x,y in [(15.8,12),(40.5,12),(40.5,34),(15.8,34)]:o.Append(mm(x),mm(y))
b.Add(z)
# Clock resistor escapes avoid via-in-pad. Remaining traces will be length checked.
for ref in ['R16','R17']:
 for pad in b.FindFootprintByReference(ref).Pads():
  x,y=p.ToMM(pad.GetPosition().x),p.ToMM(pad.GetPosition().y);dest=(x+(-.8 if pad.GetNumber()=='1' else .8),y)
  t=p.PCB_TRACK(b);t.SetStart(pad.GetPosition());t.SetEnd(v(*dest));t.SetWidth(mm(.125));t.SetLayer(p.F_Cu);t.SetNet(pad.GetNet());t.SetLocked(True);b.Add(t)
  t=p.PCB_VIA(b);t.SetPosition(v(*dest));t.SetWidth(mm(.45));t.SetDrill(mm(.2));t.SetLayerPair(p.F_Cu,p.B_Cu);t.SetNet(pad.GetNet());t.SetLocked(True);b.Add(t)
for f in b.GetFootprints():
 ref=f.GetReference()
 if ref in by:
  by[ref].update(xy=[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)],angle=f.GetOrientationDegrees(),side='B' if f.IsFlipped() else 'F')
 p.PCB_IO_MGR.FindPlugin(p.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(R/'library/Card.pretty'),f)
(R/'source/components.json').write_text(json.dumps(parts,indent=2)+'\n');b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
print('Memory placement, decoupling, clock escapes and 1.8 V plane completed')
