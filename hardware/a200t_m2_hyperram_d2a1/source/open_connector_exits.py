"""Give the remaining M.2 contacts clear native escape traces in a trial copy."""
from pathlib import Path
import pcbnew as p,json,shutil
R=Path(__file__).resolve().parents[1];b=p.LoadBoard(str(R/'jmr_a200t_hyperram_d2.kicad_pcb'))
names={'DIV_SEL1','GPIO_OUT6','GPIO_IN2','SYS_CLK','STAT0','VGA_R2','VGA_R1','VGA_G2'}
stubs=[];removed=[];reopened=set();mm=p.FromMM
for pad in b.FindFootprintByReference('J1').Pads():
 if pad.GetNetname() not in names:continue
 layer=p.F_Cu if pad.IsOnLayer(p.F_Cu) else p.B_Cu
 a=pad.GetPosition();end=p.VECTOR2I(a.x,mm(40.8));shape=p.SHAPE_SEGMENT(a,end,mm(.1))
 for f in b.GetFootprints():
  for other in f.Pads():
   if other.GetNetname()==pad.GetNetname() or not other.IsOnLayer(layer):continue
   assert not shape.Collide(other.GetEffectiveShape(layer),mm(.1)),(pad.GetNumber(),f.GetReference(),other.GetNumber())
 for t in list(b.GetTracks()):
  if t.GetNetname()==pad.GetNetname():continue
  via=isinstance(t,p.PCB_VIA)
  if not via and t.GetLayer()!=layer:continue
  collide=shape.Collide(t.GetEffectiveShape(layer),mm(.105))
  if via:
   q=t.GetPosition();ax,ay,ey=a.x,a.y,end.y
   dy=max(min(ay,ey)-q.y,0,q.y-max(ay,ey));distance=((ax-q.x)**2+dy**2)**.5
   collide=collide or distance<(t.GetDrill()/2+mm(.25+.05+.005))
  if collide:
   assert not t.IsLocked() or t.GetNetname()=='GND' and min(t.GetStart().y,t.GetEnd().y)>mm(38),('Fixed copper blocks contact exit',pad.GetNumber(),t.GetNetname(),list(t.GetStart()),list(t.GetEnd()))
   b.Remove(t);removed.append(t);reopened.add(t.GetNetname())
 track=p.PCB_TRACK(b);track.SetStart(a);track.SetEnd(end);track.SetLayer(layer);track.SetWidth(mm(.1));track.SetNet(pad.GetNet());track.SetLocked(True);b.Add(track);stubs.append(dict(net=pad.GetNetname(),pin=pad.GetNumber(),layer=b.GetLayerName(layer)))
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(R/'review/neck-trial.kicad_pcb'),b);shutil.copy2(R/'jmr_a200t_hyperram_d2.kicad_pro',R/'review/neck-trial.kicad_pro')
(R/'review/connector-exit-repair.json').write_text(json.dumps(dict(stubs=stubs,removed_segments=len(removed),reopened_nets=sorted(reopened)),indent=2)+'\n')
print('Created',len(stubs),'clear contact escapes; reopened',sorted(reopened),flush=True)
import os;os._exit(0)
