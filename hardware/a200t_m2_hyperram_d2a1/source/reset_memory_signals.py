from pathlib import Path
import pcbnew as p
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(path));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));held=[]
for t in list(b.GetTracks()):
 if t.GetNetname().startswith('HR_') and t.GetNetname()!='HR_1V8':b.Remove(t);held.append(t)
def escape(pad,dest,w=.15):
 t=p.PCB_TRACK(b);t.SetStart(pad.GetPosition());t.SetEnd(v(*dest));t.SetWidth(mm(w));t.SetLayer(p.F_Cu);t.SetNetCode(pad.GetNetCode());t.SetLocked(True);b.Add(t)
 t=p.PCB_VIA(b);t.SetPosition(v(*dest));t.SetWidth(mm(.45));t.SetDrill(mm(.2));t.SetLayerPair(p.F_Cu,p.B_Cu);t.SetNetCode(pad.GetNetCode());t.SetLocked(True);b.Add(t)
for ref in ['U1','U6','R16','R17']:
 f=b.FindFootprintByReference(ref)
 for pad in f.Pads():
  if not pad.GetNetname().startswith('HR_') or pad.GetNetname()=='HR_1V8':continue
  x,y=p.ToMM(pad.GetPosition().x),p.ToMM(pad.GetPosition().y)
  dest=(x+(-.8 if pad.GetNumber()=='1' else .8),y) if ref.startswith('R') else (x+.5,y+.5)
  escape(pad,dest,.125 if ref.startswith('R') else .15)
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
