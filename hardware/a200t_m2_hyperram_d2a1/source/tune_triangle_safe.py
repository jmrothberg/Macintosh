"""Add checked, chamfered length compensation; never relax board rules."""
from pathlib import Path
import pcbnew as p, math, json, subprocess, runpy, sys, collections, shutil
R=Path(__file__).resolve().parents[1]; P=R/'trial_triangle_safe.kicad_pcb'
sys.argv=[str(R/'source/measure_hyperbus.py'),str(P)]
m=runpy.run_path(sys.argv[0]); b=m['b']; mm=p.FromMM
v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
xy=lambda q:(p.ToMM(q.x),p.ToMM(q.y))
pro=P.with_suffix('.kicad_pro').read_bytes()
shutil.copy2(P,R/'review/before-triangle-tuning.kicad_pcb')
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
    shared=[x for x in [aa,cc] for y in ends if math.dist(x,y)<.0001]
    if shared:
     end=shared[0];other=next((x for x in [aa,cc] if math.dist(x,end)>.0001),None);oldother=next((x for x in ends if math.dist(x,end)>.0001),None)
     if other and oldother:
      aa1=(other[0]-end[0],other[1]-end[1]);aa2=(oldother[0]-end[0],oldother[1]-end[1])
      if sum(x*y for x,y in zip(aa1,aa2))/math.hypot(*aa1)/math.hypot(*aa2)>.5:return False
     continue
   if shape.Collide(q.GetEffectiveShape(layer),mm(.23)):return False
  for prev in new[:-1]:
   if shape.Collide(prev,mm(.23)):return False
  new.append(shape)
 return True
# Same-net test prevents copper self-contact; native DRC enforces different-net spacing.

for net in ['HR_DQ0','HR_DQ7','HR_DQ4','HR_DQ1']:
 for iteration in range(30):
  before=measure(net);need=26.65-before['equivalent_outer_mm']
  if need<.9:break
  opts=[t for t in b.GetTracks() if t.GetNetname()==net and not isinstance(t,p.PCB_VIA) and t.GetLayer() in [0,2] and p.ToMM(t.GetLength())>.6]
  opts.sort(key=lambda t:t.GetLength(),reverse=True);caches={};accepted=False
  for fraction in [1,.75,.5,.25,.125]:
   gain=need*fraction
   if gain<.2:continue
   for t in opts:
    a=xy(t.GetStart());c=xy(t.GetEnd());L=math.dist(a,c);dx,dy=(c[0]-a[0])/L,(c[1]-a[1])/L;layer=t.GetLayer()
    if layer not in caches:caches[layer]=spatial(net,layer)
    # Constant-perimeter ellipse provides all one-apex detours of this gain.
    A=(L+gain)/2;B=math.sqrt(A*A-L*L/4)
    for k in range(2,360,2):
     theta=math.radians(k);u=L/2+A*math.cos(theta);w=B*math.sin(theta)
     apex=(a[0]+u*dx-w*dy,a[1]+u*dy+w*dx);points=[a,apex,c]
     va=(a[0]-apex[0],a[1]-apex[1]);vc=(c[0]-apex[0],c[1]-apex[1]);cosang=sum(x*y for x,y in zip(va,vc))/math.hypot(*va)/math.hypot(*vc)
     if cosang>.5:continue
     ownpads=[q for f in b.GetFootprints() for q in f.Pads() if q.GetNetname()==net and q.IsOnLayer(layer)]
     padbad=False
     for aa,cc in zip(points,points[1:]):
      shape=p.SHAPE_SEGMENT(v(*aa),v(*cc),t.GetWidth())
      for pad in ownpads:
       pos=xy(pad.GetPosition());rad=min(p.ToMM(pad.GetSize().x),p.ToMM(pad.GetSize().y))/2
       if min(math.dist(aa,pos),math.dist(cc,pos))<rad:continue
       if shape.Collide(pad.GetEffectiveShape(layer),mm(.1)):padbad=True;break
      if padbad:break
     if padbad:continue
     if not clear(points,t.GetWidth(),*caches[layer]) or not self_clear(points,t):continue
     added=[];b.Remove(t)
     for aa,cc in zip(points,points[1:]):
      q=p.PCB_TRACK(b);q.SetStart(v(*aa));q.SetEnd(v(*cc));q.SetWidth(t.GetWidth());q.SetLayer(layer);q.SetNetCode(t.GetNetCode());b.Add(q);added.append(q)
     after=measure(net)
     if after['interior_crossings'] or abs(after['equivalent_outer_mm']-before['equivalent_outer_mm']-gain)>.015:
      for q in added:b.Remove(q)
      keep.extend(added);b.Add(t);continue
     b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b);P.with_suffix('.kicad_pro').write_bytes(pro)
     subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(R/'review/triangle-safe-drc.json'),str(P)],check=True,stdout=subprocess.DEVNULL)
     d=json.loads((R/'review/triangle-safe-drc.json').read_text())
     if d['unconnected_items'] or d['violations']:
      for q in added:b.Remove(q)
      keep.extend(added);b.Add(t);continue
     keep.append(t);accepted=True;log.append(dict(net=net,before=before['equivalent_outer_mm'],after=after['equivalent_outer_mm'],layer=layer,points=points));print('TUNED',net,round(after['equivalent_outer_mm'],4),flush=True);break
    if accepted:break
   if accepted:break
  if not accepted:print('NO SPACE',net,need,flush=True);break
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b);P.with_suffix('.kicad_pro').write_bytes(pro)
(R/'review/triangle-safe-tuning.json').write_text(json.dumps(log,indent=2)+'\n')
import os;os._exit(0)
