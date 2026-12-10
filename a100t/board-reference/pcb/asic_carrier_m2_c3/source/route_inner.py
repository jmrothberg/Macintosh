"""Short local inner-layer route between existing through vias, checked by native DRC."""
from pathlib import Path
import sys,json,subprocess
prefix=(Path(__file__).with_name('patch_residual.py')).read_text().split('report=drc();log=')[0]
exec(compile(prefix,'routing_helpers','exec'))
net=sys.argv[2];sx,sy,ex,ey=map(float,sys.argv[3:7]);before=drc();b=p.LoadBoard(str(PATH));obs=[]
for f in b.GetFootprints():
 for pad in f.Pads():
  if not pad.IsOnLayer(p.In2_Cu) and pad.GetAttribute()!=p.PAD_ATTRIB_NPTH:continue
  obs.append({'kind':'pad','pos':xy(pad.GetPosition()),'size':xy(pad.GetSize()),'angle':pad.GetOrientationDegrees(),'circle':pad.GetShape()==p.PAD_SHAPE_CIRCLE,'npth':pad.GetAttribute()==p.PAD_ATTRIB_NPTH,'net':pad.GetNetname(),'layers':[0,2]})
for t in b.GetTracks():
 via=isinstance(t,p.PCB_VIA)
 if via or t.GetLayer()==p.In2_Cu:obs.append({'kind':'track','via':via,'a':xy(t.GetStart()),'b':xy(t.GetEnd()),'width':p.ToMM(t.GetWidth(0) if via else t.GetWidth()),'net':t.GetNetname(),'layers':[0,2]})
(W/'inner-obstacles.json').write_text(json.dumps(obs));out=W/'inner-route.json'
r=subprocess.run([PY,str(R/'source/route_patch_grid.py'),str(W/'inner-obstacles.json'),net,str(sx),str(sy),str(ex),str(ey),str(out),'2','2','.2'],capture_output=True,text=True);print(r.stdout,flush=True)
if r.returncode:raise SystemExit(r.returncode)
pts=[[sx,sy,2]]+json.loads(out.read_text())['points']+[[ex,ey,2]]
for a,c in zip(pts,pts[1:]):
 if a[:2]==c[:2]:continue
 t=p.PCB_TRACK(b);t.SetStart(v(*a[:2]));t.SetEnd(v(*c[:2]));t.SetWidth(mm(.2));t.SetLayer(p.In2_Cu);t.SetNetCode(b.FindNet(net).GetNetCode());b.Add(t)
backup=PATH.read_bytes();pr=PATH.with_suffix('.kicad_pro').read_bytes();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(PATH),b);PATH.with_suffix('.kicad_pro').write_bytes(pr);after=drc();errors=[x for x in after['violations'] if x['type'] not in ['track_dangling','via_dangling']]
if errors or len(after['unconnected_items'])>=len(before['unconnected_items']):PATH.write_bytes(backup);print(errors);raise SystemExit('Rejected')
print('ACCEPTED',net,len(after['unconnected_items']),'remaining')
