"""Route native DRC endpoints on outer layers, accepting only DRC-clean improvements."""
from pathlib import Path
import pcbnew as p,json,subprocess,sys,re,shutil,os,gc
gc.disable()
_boards=[]
R=Path(__file__).resolve().parents[1];PATH=Path(sys.argv[1]);W=R/'review/routing'/PATH.stem;W.mkdir(parents=True,exist_ok=True);PY='/usr/bin/python3'
LAYERS=[4,14,0,6,12,2] if os.environ.get('JMR_GROUND_ROUTES') else [0,6,12,2,8,10] if os.environ.get('JMR_MIXED_POWER_LAYERS') else [0,6,12,2]
if os.environ.get('JMR_ROUTING_LAYERS'):LAYERS=list(map(int,os.environ['JMR_ROUTING_LAYERS'].split(',')))
mm=p.FromMM
v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
xy=lambda q:[p.ToMM(q.x),p.ToMM(q.y)]
def extract(b):
 out=[]
 outline=p.SHAPE_POLY_SET();assert b.GetBoardPolygonOutlines(outline,False) and outline.OutlineCount()==1
 contour=outline.COutline(0);out.append({'kind':'outline','points':[xy(contour.CPoint(i)) for i in range(contour.PointCount())],'net':'__edge','layers':LAYERS})
 for f in b.GetFootprints():
  for pad in f.Pads():
   layers=[i for i in LAYERS if pad.IsOnLayer(i)]
   npth=pad.GetAttribute()==p.PAD_ATTRIB_NPTH
   if npth:layers=[0,4,6,8,10,12,14,2]
   if layers:
    pos=xy(pad.GetPosition());size=xy(pad.GetSize());angle=pad.GetOrientationDegrees()
    polygons=[]
    if pad.GetShape()==p.PAD_SHAPE_CUSTOM:
     poly=p.SHAPE_POLY_SET();pad.TransformShapeToPolygon(poly,pad.GetLayer(),0,mm(.002),p.ERROR_OUTSIDE)
     for k in range(poly.OutlineCount()):
      contour=poly.COutline(k);polygons.append([xy(contour.CPoint(i)) for i in range(contour.PointCount())])
    out.append({'kind':'pad','pos':pos,'size':size,'angle':angle,'circle':pad.GetShape()==p.PAD_SHAPE_CIRCLE,'npth':npth,'net':pad.GetNetname(),'layers':layers,'polygons':polygons})
  for z in f.Zones():
   if not z.GetIsRuleArea() or not (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):continue
   q=z.GetBoundingBox();out.append({'kind':'keepout','box':[p.ToMM(q.GetX()),p.ToMM(q.GetY()),p.ToMM(q.GetRight()),p.ToMM(q.GetBottom())],'net':'__keepout','layers':[i for i in LAYERS if z.IsOnLayer(i)] if z.GetDoNotAllowTracks() else []})
 for z in b.Zones():
  if not z.GetIsRuleArea() or not (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):continue
  q=z.GetBoundingBox();out.append({'kind':'keepout','box':[p.ToMM(q.GetX()),p.ToMM(q.GetY()),p.ToMM(q.GetRight()),p.ToMM(q.GetBottom())],'net':'__keepout','layers':[i for i in LAYERS if z.IsOnLayer(i)] if z.GetDoNotAllowTracks() else []})
 for t in b.GetTracks():
  via=isinstance(t,p.PCB_VIA);out.append({'kind':'track','via':via,'a':xy(t.GetStart()),'b':xy(t.GetEnd()),'width':p.ToMM(t.GetWidth(p.F_Cu) if via else t.GetWidth()),'drill':p.ToMM(t.GetDrill()) if via else 0,'net':t.GetNetname(),'layers':[0,4,6,8,10,12,14,2] if via else [t.GetLayer()]})
 return out
def drc():
 subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(W/'patch-drc.json'),str(PATH)],check=True,stdout=subprocess.DEVNULL)
 return json.loads((W/'patch-drc.json').read_text())
report=drc();log=[];failed=set()
assert not [e for e in report['violations'] if e['severity']=='error' and e['type'] not in ['track_dangling','via_dangling']], 'Resolve existing electrical/placement errors before routing'
for attempt in range(400):
 targets=report['unconnected_items'];chosen=None
 candidates=json.loads(Path(os.environ['JMR_FORCE_PAIRS_JSON']).read_text()) if os.environ.get('JMR_FORCE_PAIRS_JSON') else [json.loads(Path(os.environ['JMR_FORCE_PAIR_JSON']).read_text())] if os.environ.get('JMR_FORCE_PAIR_JSON') else targets
 for item in candidates:
  a,c=item['items'][:2];key=json.dumps(item,sort_keys=True)
  if os.environ.get('JMR_LEFT_BREAKOUT') and not (min(a['pos']['x'],c['pos']['x'])<23 and 23<max(a['pos']['x'],c['pos']['x'])<27):continue
  if key in failed:continue
  net=re.search(r'\[(.*)\]',a['description']).group(1)
  if os.environ.get('JMR_SKIP_PREFIX') and net.startswith(os.environ['JMR_SKIP_PREFIX']):continue
  if len(sys.argv)>2 and net not in sys.argv[2:]:continue
  chosen=(a,c,key,net);break
 if chosen is None:break
 a,c,key,net=chosen
 if "of J1 on" in c["description"]:a,c=c,a
 board=p.LoadBoard(str(PATH));_boards.append(board);original_a,original_c=a,c
 if c['description'].startswith('Zone'):
  candidates=[]
  for t in board.GetTracks():
   if not isinstance(t,p.PCB_VIA) or t.GetNetname()!=net:continue
   x,y=xy(t.GetPosition());inside=1.5<x<78.5 and 5.5<y<74.5
   if inside:candidates.append((abs(x-a['pos']['x'])+abs(y-a['pos']['y']),x,y))
  if not candidates:failed.add(key);continue
  _,x,y=min(candidates);c={'description':'Via','pos':{'x':x,'y':y}}
 def anchor(item):
  xx,yy=item['pos']['x'],item['pos']['y'];desc=item['description']
  layer=next((lid for name,lid in [('B.Cu',2),('In2.Cu',6),('In5.Cu',12),('In3.Cu',8),('In4.Cu',10),('In1.Cu',4),('In6.Cu',14)] if 'on '+name in desc),0)
  # A native DRC endpoint at an FPGA pad can be reached through its existing dogbone.
  near=[]
  for t in board.GetTracks():
   if isinstance(t,p.PCB_VIA) and t.GetNetname()==net:
    tx,ty=xy(t.GetPosition());d=(tx-xx)**2+(ty-yy)**2
    if d<.53:near.append((d,tx,ty))
  if near:
   _,xx,yy=min(near);layer=-1
  return {'description':desc,'pos':{'x':xx,'y':yy}},layer
 a,sl=anchor(a);c,el=anchor(c)
 (W/'obstacles.json').write_text(json.dumps(extract(board)));routepath=W/'grid-route.json'
 signal_width=float(os.environ.get('JMR_SIGNAL_WIDTH','.15'));assert .1<=signal_width<=.15
 width=.6 if net in ['VIN_5V','AUX_5V_IN'] else .25 if net=='FPGA_1V8' else .15 if net in ['GND','FPGA_1V0','FPGA_3V3','HOST_3V3'] else signal_width
 args=[PY,str(R/'source/route_patch_grid.py'),str(W/'obstacles.json'),net,str(a['pos']['x']),str(a['pos']['y']),str(c['pos']['x']),str(c['pos']['y']),str(routepath),str(el),str(sl),str(width)]
 if os.environ.get('JMR_COMPONENT_ANCHORS'):
  board.BuildConnectivity();conn=board.GetConnectivity()
  canonical={q.m_Uuid.AsString():q for f in board.GetFootprints() for q in f.Pads()}
  canonical.update({q.m_Uuid.AsString():q for q in board.GetTracks()})
  def connected_anchors(item,fallback,layer):
   first=canonical.get(item.get('uuid'));todo=[first] if first is not None else [];seen=set();points=[]
   while todo:
    q=todo.pop();uid=q.m_Uuid.AsString()
    if uid in seen:continue
    seen.add(uid);q=canonical.get(uid,q)
    if q.GetNetname()!=net:continue
    # GetConnectedTracks excludes vias. GetConnectedItems includes them (some
    # SWIG results are typed PCB_TRACK; resolve through canonical below).
    todo.extend(list(conn.GetConnectedItems(q)))
    if isinstance(q,p.PCB_VIA):points.append([*xy(q.GetPosition()),-1])
    elif isinstance(q,p.PAD):
     ls=[z for z in LAYERS if q.IsOnLayer(z)]
     if ls:points.append([*xy(q.GetPosition()),-1 if len(ls)==len(LAYERS) else ls[0]])
    elif isinstance(q,p.PCB_TRACK) and q.GetLayer() in LAYERS:
     aa,bb=xy(q.GetStart()),xy(q.GetEnd());count=max(1,int(((aa[0]-bb[0])**2+(aa[1]-bb[1])**2)**.5/.5))
     points.extend([[aa[0]+(bb[0]-aa[0])*i/count,aa[1]+(bb[1]-aa[1])*i/count,q.GetLayer()] for i in range(count+1)])
   return points or [[fallback['pos']['x'],fallback['pos']['y'],layer]]
  anchorpath=W/'component-anchors.json';anchorpath.write_text(json.dumps({'starts':connected_anchors(original_a,a,sl),'ends':connected_anchors(original_c,c,el)}));args.append(str(anchorpath))
 result=subprocess.run(args,capture_output=True,text=True);print(result.stdout.strip(),result.stderr[-300:],flush=True)
 if result.returncode:failed.add(key);log.append({'net':net,'accepted':False,'result':result.stdout});continue
 route=json.loads(routepath.read_text())
 sl=route['points'][0][2];el=route['points'][-1][2]
 a['pos']={'x':route['start'][0],'y':route['start'][1]};c['pos']={'x':route['end'][0],'y':route['end'][1]}
 pts=[[a['pos']['x'],a['pos']['y'],sl]]+route['points']+[[c['pos']['x'],c['pos']['y'],el]]
 for aa,bb in zip(pts,pts[1:]):
  if aa[2]!=bb[2]:
   t=p.PCB_VIA(board);t.SetPosition(v(*aa[:2]));t.SetWidth(mm(.45));t.SetDrill(mm(.2));t.SetViaType(p.VIATYPE_THROUGH);t.SetLayerPair(0,2)
   t.SetIsFree(True)
  elif aa[:2]!=bb[:2]:
   t=p.PCB_TRACK(board);t.SetStart(v(*aa[:2]));t.SetEnd(v(*bb[:2]));t.SetWidth(mm(width));t.SetLayer(aa[2])
  else:continue
  t.SetNetCode(board.FindNet(net).GetNetCode());board.Add(t)
 backup=PATH.read_bytes();pro=PATH.with_suffix('.kicad_pro');pr=pro.read_bytes();board.BuildConnectivity();filler=p.ZONE_FILLER(board);filler.Fill(board.Zones());p.SaveBoard(str(PATH),board);pro.write_bytes(pr)
 after=drc();errors=[i for i in after['violations'] if i['severity']=='error' and i['type'] not in ['track_dangling','via_dangling']]
 if errors or (len(after['unconnected_items'])>len(targets) if os.environ.get('JMR_WAYPOINT_ROUTE') and os.environ.get('JMR_FORCE_PAIRS_JSON') else len(after['unconnected_items'])>=len(targets)):
  PATH.write_bytes(backup);failed.add(key);log.append({'net':net,'accepted':False,'errors':errors});print('REJECTED',net,len(errors),flush=True)
 else:
  report=after;log.append({'net':net,'accepted':True,'remaining':len(report['unconnected_items'])});print('ACCEPTED',net,len(report['unconnected_items']),flush=True)
  if os.environ.get('JMR_FORCE_PAIRS_JSON'):failed.add(key)
 (W/'residual-log.json').write_text(json.dumps(log,indent=2))
 if os.environ.get('JMR_ACCEPT_LIMIT') and sum(x.get('accepted',False) for x in log)>=int(os.environ['JMR_ACCEPT_LIMIT']):break
print('Remaining',len(report['unconnected_items']))
