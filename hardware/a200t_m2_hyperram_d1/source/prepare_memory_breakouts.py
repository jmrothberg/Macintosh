from pathlib import Path
import pcbnew as p,json
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d1.kicad_pcb';b=p.LoadBoard(str(path));held=[];mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));order=['HR_DQ2','HR_RWDS','HR_DQ4','HR_DQ3','HR_DQ0','HR_DQ1','HR_DQ5','HR_DQ6','HR_DQ7'];records=[]
for t in list(b.GetTracks()):
 if t.GetNetname() in order:b.Remove(t);held.append(t)
def via(net,pt):
 t=p.PCB_VIA(b);t.SetPosition(v(*pt));t.SetWidth(mm(.45));t.SetDrill(mm(.2));t.SetLayerPair(p.F_Cu,p.B_Cu);t.SetIsFree(True);t.SetNet(b.FindNet(net));b.Add(t);return t
for ref in ['U1','U6']:
 for a in b.FindFootprintByReference(ref).Pads():
  if a.GetNetname() not in order:continue
  x,y=p.ToMM(a.GetPosition().x),p.ToMM(a.GetPosition().y);end=(x+.5,y+.5)
  t=p.PCB_TRACK(b);t.SetStart(a.GetPosition());t.SetEnd(v(*end));t.SetWidth(mm(.15));t.SetLayer(p.F_Cu);t.SetNet(a.GetNet());t.SetLocked(True);b.Add(t);q=via(a.GetNetname(),end);q.SetLocked(True)
for i,net in enumerate(order):
 pt=(26.5,23+i*.8);q=via(net,pt);records.append(dict(net=net,via_uuid=q.m_Uuid.AsString(),xy=pt))
(R/'review/memory-breakouts.json').write_text(json.dumps(records,indent=2)+'\n');b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
