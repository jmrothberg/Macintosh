"""C3 controlled USB corridor and short, top-layer crystal connections."""
from pathlib import Path
import pcbnew as p,json,shutil
R=Path(__file__).resolve().parents[1];P=R/'jmr_carrier_c2.kicad_pcb';b=p.LoadBoard(str(P));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));keep=[];fs={f.GetReference():f for f in b.GetFootprints()}
cs=json.loads((R/'source/selected-parts.json').read_text());by={c['ref']:c for c in cs}
for t in b.GetTracks():
 if t.GetNetname() in ['USB_CON_DP','USB_CON_DM','FTDI_XI','FTDI_XO','FTDI_REF']:keep.append(t);b.Remove(t)
for ref in ['Y2','R105','C100','C101']:
 f=fs[ref]
 for t in b.GetTracks():
  if any(t.GetNetCode()==pad.GetNetCode() and (pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd())) for pad in f.Pads()):keep.append(t);b.Remove(t)
for ref,xy,a in [('Y2',(134,35.1),180),('R105',(135.7,37.5),180)]:fs[ref].SetPosition(v(*xy));fs[ref].SetOrientationDegrees(a);by[ref].update(xy=list(xy),angle=a)
for ref,xy in [('C100',(132.7,32.7)),('C101',(132.7,37.5))]:
 old=fs[ref];path=old.GetPath();keep.append(old);b.Remove(old);fp='C_0402_1005Metric';src=Path('/usr/share/kicad/footprints/Capacitor_SMD.pretty')/(fp+'.kicad_mod');shutil.copy2(src,R/'library/JMR.pretty'/src.name)
 f=p.FootprintLoad(str(R/'library/JMR.pretty'),fp);f.SetReference(ref);f.SetValue('12p');f.SetFPID(p.LIB_ID('JMR',fp));f.SetPosition(v(*xy));f.SetPath(path);f.Reference().SetLayer(p.F_Fab);f.Value().SetVisible(False)
 for pad in f.Pads():pad.SetNet(b.FindNet(by[ref]['pins'][pad.GetNumber()]))
 b.Add(f);fs[ref]=f;by[ref].update(xy=list(xy),mpn='0402CG120J500NT',manufacturer='FH (Fenghua)',lcsc='C1661334',footprint='Capacitor_SMD:'+fp,local_fp='JMR:'+fp)
def route(net,pts,w=.15):
 for a,c in zip(pts,pts[1:]):
  t=p.PCB_TRACK(b);t.SetStart(v(*a));t.SetEnd(v(*c));t.SetWidth(mm(w));t.SetLayer(p.F_Cu);t.SetNetCode(b.FindNet(net).GetNetCode());b.Add(t)
# The 0.30mm / 0.20mm pair targets 90ohm on the specified JLC stackup;
# fabrication impedance confirmation is required. Neck down only at IC pads.
route('USB_CON_DM',[(150.65,22.8517),(150.65,24.5),(149.95,25.2),(149.95,28.1375),(149.95,30.15),(148.2,31.9),(131.5,31.9),(131,32.4),(131,38.25),(137.5,38.25)],.3)
route('USB_CON_DP',[(150,22.8517),(150,24.3),(149.85,24.45),(148.65,24.45),(148.05,25.05),(148.05,28.1375),(148.05,30.1),(146.75,31.4),(131.2929,31.4),(130.5,32.1929),(130.5,38.75),(137.5,38.75)],.3)
route('USB_CON_DM',[(137.5,38.25),(138.325,38.25)]);route('USB_CON_DP',[(137.5,38.75),(138.325,38.75)])
def pos(ref,pin):q=fs[ref].FindPadByNumber(str(pin)).GetPosition();return [p.ToMM(q.x),p.ToMM(q.y)]
route('FTDI_XI',[pos('Y2',1),(136.5,34.25),(137.15,34.9),(137.15,35.75),pos('U4',2)])
route('FTDI_XI',[pos('C100',1),(132.22,33.3),(135.45,33.3),pos('Y2',1)])
route('FTDI_XO',[pos('Y2',3),(132.55,36.85),(136.7,36.85),(137.3,36.25),pos('U4',3)])
route('FTDI_XO',[pos('C101',1),(132.22,36.85),(132.55,36.85)])
route('FTDI_REF',[pos('R105',1),(137.2,37.5),(137.45,37.75),pos('U4',6)])
for name in ['selected-parts.json','components.json']:(R/'source'/name).write_text(json.dumps(cs,indent=2)+'\n')
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b)
