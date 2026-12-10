"""Route native DRC endpoints on outer layers, accepting only DRC-clean improvements."""
from pathlib import Path
import pcbnew as p,json,subprocess,sys,re,shutil,copy
R=Path(__file__).resolve().parents[1];PATH=Path(sys.argv[1]);W=R/'review/routing';PY='/home/jonathan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
mm=p.FromMM
v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
xy=lambda q:[p.ToMM(q.x),p.ToMM(q.y)]
def extract(b):
 out=[]
 for f in b.GetFootprints():
  for pad in f.Pads():
   layers=[i for i in [p.F_Cu,p.B_Cu] if pad.IsOnLayer(i)]
   npth=pad.GetAttribute()==p.PAD_ATTRIB_NPTH
   if npth:layers=[0,2]
   if layers:
    pos=xy(pad.GetPosition());size=xy(pad.GetSize());angle=pad.GetOrientationDegrees()
    if pad.GetShape()==p.PAD_SHAPE_CUSTOM:
     sh=pad.GetEffectiveShape(p.F_Cu);q=sh.BBox();pos=[p.ToMM(q.GetX()+q.GetWidth()/2),p.ToMM(q.GetY()+q.GetHeight()/2)];size=[p.ToMM(q.GetWidth()),p.ToMM(q.GetHeight())];angle=0
    out.append({'kind':'pad','pos':pos,'size':size,'angle':angle,'circle':pad.GetShape()==p.PAD_SHAPE_CIRCLE,'npth':npth,'net':pad.GetNetname(),'layers':layers})
  for z in f.Zones():
   if not z.GetIsRuleArea():continue
   q=z.GetBoundingBox();out.append({'kind':'keepout','box':[p.ToMM(q.GetX()),p.ToMM(q.GetY()),p.ToMM(q.GetRight()),p.ToMM(q.GetBottom())],'net':'__keepout','layers':[i for i in [0,2] if z.IsOnLayer(i)]})
 for t in b.GetTracks():
  via=isinstance(t,p.PCB_VIA);out.append({'kind':'track','via':via,'a':xy(t.GetStart()),'b':xy(t.GetEnd()),'width':p.ToMM(t.GetWidth(p.F_Cu) if via else t.GetWidth()),'net':t.GetNetname(),'layers':[0,2] if via else [t.GetLayer()]})
 return out
def drc():
 subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(W/'patch-drc.json'),str(PATH)],check=True,stdout=subprocess.DEVNULL)
 return json.loads((W/'patch-drc.json').read_text())
report=drc();log=[];failed=set();alive=[]
for attempt in range(20):
 targets=report['unconnected_items'];chosen=None
 for item in targets:
  a,c=item['items'][:2];key=json.dumps(item,sort_keys=True)
  if key in failed:continue
  net=re.search(r'\[([^]]+)\]',a['description']).group(1)
  if len(sys.argv)>2 and net not in sys.argv[2:]:continue
  chosen=(copy.deepcopy(a),copy.deepcopy(c),key,net);break
 if chosen is None:break
 a,c,key,net=chosen;board=p.LoadBoard(str(PATH));alive.append(board)
 if c['description'].startswith('Zone'):
  candidates=[]
  for t in board.GetTracks():
   if not isinstance(t,p.PCB_VIA) or t.GetNetname()!=net:continue
   x,y=xy(t.GetPosition());inside=(x<152.6 or y<29.6) if net in ['GND','VDD_IO'] else x>156.4 and y>33.4
   if inside:candidates.append((abs(x-a['pos']['x'])+abs(y-a['pos']['y']),x,y))
  if not candidates:failed.add(key);continue
  _,x,y=min(candidates);c={'description':'Via','pos':{'x':x,'y':y}}
 # DRC descriptions anchor tracks at their start, not at the nearest copper.
 # Use the closest point on that exact segment to avoid long or blocked detours.
 tracks={t.m_Uuid.AsString():t for t in board.GetTracks()}
 for item,other in [(a,c),(c,a)]:
  t=tracks.get(item.get('uuid'))
  if t is None or isinstance(t,p.PCB_VIA):continue
  aa=xy(t.GetStart());bb=xy(t.GetEnd());dx=bb[0]-aa[0];dy=bb[1]-aa[1];den=dx*dx+dy*dy
  if den:
   f=max(0,min(1,((other['pos']['x']-aa[0])*dx+(other['pos']['y']-aa[1])*dy)/den))
   item['pos']={'x':round(aa[0]+f*dx,6),'y':round(aa[1]+f*dy,6)}
 sl=2 if 'on B.Cu' in a['description'] else 0;el=2 if 'on B.Cu' in c['description'] else 0
 (W/'obstacles.json').write_text(json.dumps(extract(board)));routepath=W/'grid-route.json';width=.3 if net in ['V5','KB_5V','ISO_5V'] else .15
 args=[PY,str(R/'source/route_patch_grid.py'),str(W/'obstacles.json'),net,str(a['pos']['x']),str(a['pos']['y']),str(c['pos']['x']),str(c['pos']['y']),str(routepath),str(el),str(sl),str(width)]
 result=subprocess.run(args,capture_output=True,text=True);print(result.stdout.strip(),result.stderr[-300:],flush=True)
 if result.returncode:failed.add(key);log.append({'net':net,'accepted':False,'result':result.stdout});continue
 route=json.loads(routepath.read_text());pts=[[a['pos']['x'],a['pos']['y'],sl]]+route['points']+[[c['pos']['x'],c['pos']['y'],el]]
 for aa,bb in zip(pts,pts[1:]):
  if aa[2]!=bb[2]:
   if any(pad.GetNetname()==net and pad.IsOnLayer(p.F_Cu) and pad.IsOnLayer(p.B_Cu) and pad.HitTest(v(*aa[:2])) for f in board.GetFootprints() for pad in f.Pads()):continue
   t=p.PCB_VIA(board);t.SetPosition(v(*aa[:2]));t.SetWidth(mm(.6));t.SetDrill(mm(.3));t.SetViaType(p.VIATYPE_THROUGH);t.SetLayerPair(0,2)
  elif aa[:2]!=bb[:2]:
   t=p.PCB_TRACK(board);t.SetStart(v(*aa[:2]));t.SetEnd(v(*bb[:2]));t.SetWidth(mm(width));t.SetLayer(aa[2])
  else:continue
  t.SetNetCode(board.FindNet(net).GetNetCode());board.Add(t)
 backup=PATH.read_bytes();pro=PATH.with_suffix('.kicad_pro');pr=pro.read_bytes();board.BuildConnectivity();p.ZONE_FILLER(board).Fill(board.Zones());p.SaveBoard(str(PATH),board);pro.write_bytes(pr)
 after=drc();errors=[i for i in after['violations'] if i['type'] not in ['track_dangling','via_dangling']]
 if errors or len(after['unconnected_items'])>=len(targets):
  PATH.write_bytes(backup);failed.add(key);log.append({'net':net,'accepted':False,'errors':errors});print('REJECTED',net,len(errors),flush=True)
 else:report=after;log.append({'net':net,'accepted':True,'remaining':len(report['unconnected_items'])});print('ACCEPTED',net,len(report['unconnected_items']),flush=True)
 (W/'residual-log.json').write_text(json.dumps(log,indent=2))
print('Remaining',len(drc()['unconnected_items']))
