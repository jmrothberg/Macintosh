"""Clock pair: JLC standard 0.8-mm 8-layer, 0.1021-mm width / 0.35-mm gap.
Initial N launch compensation 2 mm; final lengths must be checked and tuned.
"""
from pathlib import Path
import pcbnew as p,json,math
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(path));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));held=[]
for t in list(b.GetTracks()):
 if t.GetNetname().startswith('HR_CK'):b.Remove(t);held.append(t)
for ref,y in [('R16',20.25),('R17',21.75)]:b.FindFootprintByReference(ref).SetPosition(v(25,y))
def tr(net,pts,w,layer):
 for a,z in zip(pts,pts[1:]):
  t=p.PCB_TRACK(b);t.SetStart(v(*a));t.SetEnd(v(*z));t.SetWidth(mm(w));t.SetLayer(layer);t.SetNet(b.FindNet(net));t.SetLocked(True);b.Add(t)
def via(net,pt):
 t=p.PCB_VIA(b);t.SetPosition(v(*pt));t.SetWidth(mm(.45));t.SetDrill(mm(.2));t.SetLayerPair(p.F_Cu,p.B_Cu);t.SetIsFree(True);t.SetNet(b.FindNet(net));t.SetLocked(True);b.Add(t)
for ref in ['U1','U6','R16','R17']:
 f=b.FindFootprintByReference(ref)
 for pad in f.Pads():
  net=pad.GetNetname()
  if not net.startswith('HR_CK'):continue
  x,y=p.ToMM(pad.GetPosition().x),p.ToMM(pad.GetPosition().y)
  dest=(x+(-.8 if pad.GetNumber()=='1' else .8),y) if ref.startswith('R') else (x+.5,y+.5)
  tr(net,[(x,y),dest],.1072 if ref.startswith('R') else .15,p.F_Cu);via(net,dest)
d=.4521;mit=d*(math.sqrt(2)-1);nx=33.5-d;cy=22.45+mit;corner=31.8-mit;ny=20.75+d
pp=[(26.31,20.25),(26.81,20.75),(31.8,20.75),(33.5,22.45),(33.5,24.5)]
# 1-mm launch hairpin: 2-mm compensation, 0.7-mm parallel spacing (>3 trace widths).
np=[(26.31,21.75),(26.8579,ny),(27,ny),(27,ny+1),(27.7,ny+1),(27.7,ny),(corner,ny),(nx,cy),(nx,23.4521),(32.5,24),(32.5,24.5)]
tr('HR_CK_P',pp,.1021,p.B_Cu);tr('HR_CK_N',np,.1021,p.B_Cu)
(R/'review/clock-main-paths.json').write_text(json.dumps(dict(width_mm=.1021,gap_mm=.35,p=pp,n=np,source='JLCPCB calculator observed 2026-10-26; nominal 100 ohm differential'),indent=2)+'\n')
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
