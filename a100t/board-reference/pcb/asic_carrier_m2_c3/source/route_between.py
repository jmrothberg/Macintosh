"""Route between explicitly reviewed copper points; reject any new DRC error."""
from pathlib import Path
import sys,json,subprocess
prefix=(Path(__file__).with_name('patch_residual.py')).read_text().split('report=drc();log=')[0]
exec(compile(prefix,'routing_helpers','exec'))
net=sys.argv[2];sx,sy,ex,ey=map(float,sys.argv[3:7]);sl,el=map(int,sys.argv[7:9]);width=float(sys.argv[9]) if len(sys.argv)>9 else .15
before=drc();b=p.LoadBoard(str(PATH));(W/'obstacles.json').write_text(json.dumps(extract(b)))
args=[PY,str(R/'source/route_patch_grid.py'),str(W/'obstacles.json'),net,str(sx),str(sy),str(ex),str(ey),str(W/'grid-route.json'),str(el),str(sl),str(width)]
r=subprocess.run(args,capture_output=True,text=True);print(r.stdout,r.stderr[-300:],flush=True)
if r.returncode:raise SystemExit(r.returncode)
pts=[[sx,sy,sl]]+json.loads((W/'grid-route.json').read_text())['points']+[[ex,ey,el]]
for a,c in zip(pts,pts[1:]):
 if a[2]!=c[2]:
  if any(pad.GetNetname()==net and pad.IsOnLayer(p.F_Cu) and pad.IsOnLayer(p.B_Cu) and pad.HitTest(v(*a[:2])) for f in b.GetFootprints() for pad in f.Pads()):continue
  t=p.PCB_VIA(b);t.SetPosition(v(*a[:2]));t.SetWidth(mm(.6));t.SetDrill(mm(.3));t.SetViaType(p.VIATYPE_THROUGH);t.SetLayerPair(0,2)
 elif a[:2]!=c[:2]:
  t=p.PCB_TRACK(b);t.SetStart(v(*a[:2]));t.SetEnd(v(*c[:2]));t.SetWidth(mm(width));t.SetLayer(a[2])
 else:continue
 t.SetNetCode(b.FindNet(net).GetNetCode());b.Add(t)
backup=PATH.read_bytes();pro=PATH.with_suffix('.kicad_pro');pr=pro.read_bytes();b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(PATH),b);pro.write_bytes(pr)
after=drc();errors=[x for x in after['violations'] if x['type'] not in ['track_dangling','via_dangling']]
if errors or len(after['unconnected_items'])>=len(before['unconnected_items']):
 PATH.write_bytes(backup);print('REJECTED',json.dumps(errors));raise SystemExit(1)
print('ACCEPTED',net,len(after['unconnected_items']),'remaining',flush=True)
