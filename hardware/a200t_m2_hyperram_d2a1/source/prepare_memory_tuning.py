"""Re-route three outlier data paths through explicit copper waypoints."""
from pathlib import Path
import pcbnew as p,json
R=Path(__file__).resolve().parents[1];path=R/'review/memory-direct-trial.kicad_pcb';b=p.LoadBoard(str(path));removed=[]
mm=p.FromMM;xy=lambda t:[p.ToMM(t.GetPosition().x),p.ToMM(t.GetPosition().y)]
def item(t,net,layer=None):
 return dict(description=('Via ['+net+'] on F.Cu - B.Cu') if isinstance(t,p.PCB_VIA) else 'Track ['+net+'] on '+b.GetLayerName(layer),pos=dict(zip(['x','y'],xy(t) if isinstance(t,p.PCB_VIA) else [p.ToMM(t.GetStart().x),p.ToMM(t.GetStart().y)])),uuid=t.m_Uuid.AsString())
for net,waypoint,layer in [('HR_DQ4',None,6),('HR_DQ1',(29,20),6),('HR_DQ7',(26,31),2)]:
 ts=[t for t in b.GetTracks() if t.GetNetname()==net];points={tuple(q) for t in ts if not isinstance(t,p.PCB_VIA) and t.GetLayer()==0 for q in [t.GetStart(),t.GetEnd()]}
 for t in ts:
  if not(isinstance(t,p.PCB_VIA) and tuple(t.GetPosition()) in points or not isinstance(t,p.PCB_VIA) and t.GetLayer()==0):b.Remove(t);removed.append(t)
 vias=[t for t in b.GetTracks() if isinstance(t,p.PCB_VIA) and t.GetNetname()==net]
 fp=next(a for a in b.FindFootprintByReference('U1').Pads() if a.GetNetname()==net);mp=next(a for a in b.FindFootprintByReference('U6').Pads() if a.GetNetname()==net)
 distance=lambda t,a:(t.GetPosition().x-a.GetPosition().x)**2+(t.GetPosition().y-a.GetPosition().y)**2
 src=min(vias,key=lambda t:distance(t,fp));dst=min(vias,key=lambda t:distance(t,mp))
 if waypoint:
  t=p.PCB_TRACK(b);t.SetStart(p.VECTOR2I(mm(waypoint[0]),mm(waypoint[1])));t.SetEnd(p.VECTOR2I(mm(waypoint[0]+.2),mm(waypoint[1])));t.SetLayer(layer);t.SetWidth(mm(.1072));t.SetNet(b.FindNet(net));t.SetLocked(True);b.Add(t)
  pairs=[(item(src,net),item(t,net,layer)),(item(t,net,layer),item(dst,net))]
 else:pairs=[(item(src,net),item(dst,net))]
 for i,(a,c) in enumerate(pairs):(R/f'review/tune-{net}-{i}.json').write_text(json.dumps(dict(items=[a,c]),indent=2)+'\n')
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
print('Prepared three path-length corrections',flush=True)
import os;os._exit(0)
