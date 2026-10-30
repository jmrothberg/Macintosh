"""Add checked, chamfered length compensation; never relax board rules."""
from pathlib import Path
import pcbnew as p, math, json, subprocess, runpy, sys, collections, shutil
R=Path(__file__).resolve().parents[1]; P=R/'jmr_a200t_hyperram_d2.kicad_pcb'
sys.argv=[str(R/'source/measure_hyperbus.py')]
m=runpy.run_path(sys.argv[0]); b=m['b']; mm=p.FromMM
v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
xy=lambda q:(p.ToMM(q.x),p.ToMM(q.y))
pro=P.with_suffix('.kicad_pro').read_bytes()
shutil.copy2(P,R/'review/before-zig-tuning.kicad_pcb')
log=[]; keep=[]
def measure(net):
 a=next(a for a in b.FindFootprintByReference('U1').Pads() if a.GetNetname()==net)
 c=next(a for a in b.FindFootprintByReference('U6').Pads() if a.GetNetname()==net)
 return m['measure'](net,a,c)
def spatial(net,layer):
 grid=collections.defaultdict(list); shapes=[]
 for q in [*b.GetTracks(),*(a for f in b.GetFootprints() for a in f.Pads())]:
  if q.GetNetname()==net or not q.IsOnLayer(layer):continue
  shape=q.GetEffectiveShape(layer); box=q.GetBoundingBox(); clearance=.115
  if isinstance(q,p.PCB_VIA): clearance=max(clearance,.25+p.ToMM(q.GetDrill())/2-p.ToMM(q.GetWidth(0))/2+.01)
  i=len(shapes);shapes.append((shape,mm(clearance)))
  for x in range(math.floor(p.ToMM(box.GetX())-.5),math.ceil(p.ToMM(box.GetRight())+.5)+1):
   for y in range(math.floor(p.ToMM(box.GetY())-.5),math.ceil(p.ToMM(box.GetBottom())+.5)+1):grid[(x,y)].append(i)
 return grid,shapes
def clear(points,width,grid,shapes):
 if any(not(18<x<40.5 and 12<y<40) for x,y in points[1:-1]):return False
 for a,c in zip(points,points[1:]):
  if math.dist(a,c)<.00001:continue
  shape=p.SHAPE_SEGMENT(v(*a),v(*c),width)
  ids=set()
  for x in range(math.floor(min(a[0],c[0])-.2),math.ceil(max(a[0],c[0])+.2)+1):
   for y in range(math.floor(min(a[1],c[1])-.2),math.ceil(max(a[1],c[1])+.2)+1):ids.update(grid[(x,y)])
  if any(shape.Collide(shapes[i][0],shapes[i][1]) for i in ids):return False
 return True
def self_clear(points,edited):
 layer=edited.GetLayer();width=edited.GetWidth();net=edited.GetNetname()
 own=[q for q in b.GetTracks() if q.GetNetname()==net and q.m_Uuid.AsString()!=edited.m_Uuid.AsString() and q.IsOnLayer(layer)]
 new=[]
 for aa,cc in zip(points,points[1:]):
  shape=p.SHAPE_SEGMENT(v(*aa),v(*cc),width)
  for q in own:
   if isinstance(q,p.PCB_VIA):
    if min(math.dist(aa,xy(q.GetPosition())),math.dist(cc,xy(q.GetPosition())))<.0001:continue
   else:
    ends=[xy(q.GetStart()),xy(q.GetEnd())]
    if any(math.dist(x,y)<.0001 for x in [aa,cc] for y in ends):continue
   if shape.Collide(q.GetEffectiveShape(layer),mm(.01)):return False
  for prev in new[:-1]:
   if shape.Collide(prev,mm(.01)):return False
  new.append(shape)
 return True
# Same-net test prevents copper self-contact; native DRC enforces different-net spacing.

target=26.65
for net in ['HR_RWDS','HR_DQ0','HR_DQ1','HR_DQ4','HR_DQ7']:
 for iteration in range(25):
  before=measure(net);need=target-before['equivalent_outer_mm']
  if need<.15:break
  lookup={t.m_Uuid.AsString():t for t in b.GetTracks()};seen=set();options=[]
  for e in before['path']:
   if e['layer'] not in [0,2] or e['uuid'] in seen:continue
   seen.add(e['uuid']);t=lookup[e['uuid']];a=xy(t.GetStart());c=xy(t.GetEnd());L=math.dist(a,c)
   if L>1.2:options.append((L,t,a,c))
  options.sort(key=lambda q:q[0],reverse=True);accepted=False;caches={}
  for fraction in [1,.75,.5,.25,.125]:
   gain=need*fraction
   if gain<.15:continue
   for L,t,a,c in options:
    layer=t.GetLayer()
    if layer not in caches:caches[layer]=spatial(net,layer)
    grid,shapes=caches[layer];dx,dy=(c[0]-a[0])/L,(c[1]-a[1])/L
    for period in [.8,.6,.5,.4,.3]:
     n=max(3,int((L-.4)/(period/2)));step=(L-.4)/n
     for mode in [0,1,-1]:
      def make(amp):
       mid=[(.2+step*(j+.5),amp*((1 if j%2==0 else -1) if mode==0 else mode*(1 if j%2==0 else 0))) for j in range(n)]
       local=[(0,0),(.2,0)]+mid+[(L-.2,0),(L,0)]
       return [(a[0]+u*dx-w*dy,a[1]+u*dy+w*dx) for u,w in local]
      lo,hi=0,.45
      if sum(math.dist(x,y) for x,y in zip(make(hi),make(hi)[1:]))-L<gain:continue
      for _ in range(30):
       amp=(lo+hi)/2;pts=make(amp);got=sum(math.dist(x,y) for x,y in zip(pts,pts[1:]))-L
       if got<gain:lo=amp
       else:hi=amp
      points=make((lo+hi)/2)
      if not clear(points,t.GetWidth(),grid,shapes) or not self_clear(points,t):continue
      added=[];b.Remove(t)
      for aa,cc in zip(points,points[1:]):
       q=p.PCB_TRACK(b);q.SetStart(v(*aa));q.SetEnd(v(*cc));q.SetLayer(layer);q.SetWidth(t.GetWidth());q.SetNetCode(t.GetNetCode());b.Add(q);added.append(q)
      after=measure(net)
      if after['interior_crossings'] or abs(after['equivalent_outer_mm']-before['equivalent_outer_mm']-gain)>.02:
       for q in added:b.Remove(q)
       keep.extend(added);b.Add(t);continue
      b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b);P.with_suffix('.kicad_pro').write_bytes(pro)
      subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(R/'review/zig-tuning-drc.json'),str(P)],check=True,stdout=subprocess.DEVNULL)
      d=json.loads((R/'review/zig-tuning-drc.json').read_text())
      if d['unconnected_items'] or d['violations']:
       for q in added:b.Remove(q)
       keep.extend(added);b.Add(t);continue
      keep.append(t);accepted=True;log.append(dict(net=net,before=before['equivalent_outer_mm'],after=after['equivalent_outer_mm'],layer=layer,points=points));print('ZIG TUNED',net,round(after['equivalent_outer_mm'],4),flush=True);break
     if accepted:break
    if accepted:break
   if accepted:break
  if not accepted:print('NO ZIG SPACE',net,round(need,4),flush=True);break
  (R/'review/zig-tuning.json').write_text(json.dumps(log,indent=2)+'\n')
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b);P.with_suffix('.kicad_pro').write_bytes(pro)
(R/'review/zig-tuning.json').write_text(json.dumps(log,indent=2)+'\n');print('Accepted',len(log),flush=True)
import os;os._exit(0)
