import sys,tarfile,json,re,math,collections,zipfile,io
from shapely.geometry import Point,LineString,Polygon,box
from shapely.ops import unary_union
from shapely import affinity
from PIL import Image,ImageDraw
from functools import lru_cache
from pathlib import Path
import tempfile
here=Path(__file__).resolve().parent
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(tempfile.mkdtemp(prefix='y15-cam-review-'))
root.mkdir(parents=True, exist_ok=True)
outer=zipfile.ZipFile(here/'JMR_A100T_D4_3V3_U2VIN_gerbers_Y15.zip')
tar=tarfile.open(fileobj=io.BytesIO(outer.read('ok/10162481a_y15.tgz')), mode='r:gz')
prefix='10162481a_y15/'
def read(n):return tar.extractfile(prefix+n).read().decode(errors='replace')
def xy(t):return [float(t[1])*25.4,float(t[2])*25.4]
@lru_cache(None)
def symbol(s):
 if re.fullmatch(r'r[\d.]+',s):return Point(0,0).buffer(float(s[1:])*.0254/2,quad_segs=32)
 if re.fullmatch(r's[\d.]+',s):
  a=float(s[1:])*.0254/2;return box(-a,-a,a,a)
 if s.startswith('rect'):
  a,b=map(float,s[4:].split('x'));return box(-a*.0254/2,-b*.0254/2,a*.0254/2,b*.0254/2)
 return geometry(read(f'symbols/{s}/features'))[0]
def geometry(text):
 sy={};shapes=[];lines=[];pads=[];rings=[];ring=None;spol='P'
 for line in text.splitlines():
  if not line or line.startswith(('#','@','&')):continue
  if line.startswith('$'):
   k,v=line[1:].split(maxsplit=1);sy[k]=v;continue
  t=line.split(';')[0].split();kind=t[0]
  if kind=='P':
   x,y=xy(t);g=affinity.translate(symbol(sy[t[3]]),x,y);shapes.append((g,t[4]));pads.append((x,y,sy[t[3]]))
  elif kind=='L':
   x,y,x2,y2=[float(v)*25.4 for v in t[1:5]];s=sy[t[5]]
   assert s.startswith('r'),s
   w=float(s[1:])*.0254;g=LineString([(x,y),(x2,y2)]).buffer(w/2,quad_segs=32);shapes.append((g,t[6]));lines.append({'a':[x,y],'b':[x2,y2],'w':w})
  elif kind=='A':
   sx,syy,ex,ey,cx,cy=[float(v)*25.4 for v in t[1:7]]
   a=math.atan2(syy-cy,sx-cx);b=math.atan2(ey-cy,ex-cx);radius=math.hypot(sx-cx,syy-cy)
   delta=(b-a)%(2*math.pi)
   if t[10]=='Y':delta-=2*math.pi
   steps=max(2,math.ceil(abs(delta)*radius/.003))
   pts=[(cx+radius*math.cos(a+delta*i/steps),cy+radius*math.sin(a+delta*i/steps)) for i in range(steps+1)]
   aperture=sy[t[7]];assert aperture.startswith('r'),aperture
   g=LineString(pts).buffer(float(aperture[1:])*.0254/2,quad_segs=32);shapes.append((g,t[8]))
  elif kind=='S':rings=[];spol=t[1]
  elif kind=='OB':ring=[xy(t)];hole=t[3]=='H'
  elif kind=='OS':ring.append(xy(t))
  elif kind=='OC':
   end=xy(t);cx,cy=float(t[3])*25.4,float(t[4])*25.4;sx,syy=ring[-1];radius=math.hypot(sx-cx,syy-cy)
   a=math.atan2(syy-cy,sx-cx);b=math.atan2(end[1]-cy,end[0]-cx);cw=t[5]=='Y'
   delta=(b-a)%(2*math.pi)
   if cw:delta-=2*math.pi
   steps=max(2,math.ceil(abs(delta)*radius/.003))
   ring.extend([(cx+radius*math.cos(a+delta*i/steps),cy+radius*math.sin(a+delta*i/steps)) for i in range(1,steps)])
   ring.append(end)
  elif kind=='OE':rings.append((Polygon(ring).buffer(0),hole));ring=None
  elif kind=='SE':
   g=unary_union([p for p,h in rings if not h]);holes=unary_union([p for p,h in rings if h]);g=g.difference(holes);shapes.append((g,spol))
  else:raise ValueError(kind)
 positive=unary_union([g for g,p in shapes if p=='P']);negative=unary_union([g for g,p in shapes if p=='N'])
 return positive.difference(negative),lines,pads

import pcbnew as p
b=p.LoadBoard(str(here.parents[1]/'jmr_a100t_m2_plug.kicad_pcb'))
layers={'tl':p.F_Cu,'l2':p.In1_Cu,'l3':p.In2_Cu,'bl':p.B_Cu}
def coords(v):return [p.ToMM(v.x),44-p.ToMM(v.y)]
pads=[]
for f in b.GetFootprints():
 for pad in f.Pads():
  if not pad.GetNumber() or not pad.GetNetname():continue
  pads.append({'ref':f.GetReference(),'pin':pad.GetNumber(),'net':pad.GetNetname(),'xy':coords(pad.GetPosition()),'layers':[n for n,i in layers.items() if pad.IsOnLayer(i)]})
vias=[coords(v.GetPosition()) for v in b.GetTracks() if isinstance(v,p.PCB_VIA)]
result={}
for st in ['orig','edit']:
 print('Parsing',st,flush=True)
 shapes={n:geometry(read(f'steps/{st}/layers/{n}/features'))[0] for n in layers}
 polygons={n:list(g.geoms) if g.geom_type=='MultiPolygon' else [g] for n,g in shapes.items()}
 parent={(n,i):(n,i) for n,pp in polygons.items() for i in range(len(pp))}
 def find(x):
  while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
  return x
 def union(a,b):parent[find(a)]=find(b)
 def hit(n,xy):
  q=Point(*xy);return [(n,i) for i,g in enumerate(polygons[n]) if g.distance(q)<.002]
 for via_xy in vias:
  hs=[h for n in layers for h in hit(n,via_xy)]
  for h in hs[1:]:union(hs[0],h)
 labels={};missing=[]
 for pad in pads:
  hs=[h for n in pad['layers'] for h in hit(n,pad['xy'])]
  if not hs:missing.append(pad);continue
  for h in hs[1:]:union(hs[0],h)
  labels[(pad['ref'],pad['pin'])]=(hs[0],pad['net'])
 groups=collections.defaultdict(list);nets=collections.defaultdict(set)
 for key,(h,net) in labels.items():groups[find(h)].append((key,net));nets[net].add(find(h))
 shorts=[v for v in groups.values() if len({n for key,n in v})>1]
 opens={n:len(v) for n,v in nets.items() if len(v)>1}
 result[st]={'mapped_pads':len(labels),'missing_pads':missing,'shorts':shorts,'opens':opens,'U2_connections':{pin:{'net':n,'component':str(find(h))} for (ref,pin),(h,n) in labels.items() if ref=='U2'}}
 for n in ['tl','bl']:
  g=shapes[n];scale=22;image=Image.new('RGB',(int(22*scale),int(44*scale)), 'white');d=ImageDraw.Draw(image)
  for poly in polygons[n]:
   d.polygon([(x*scale,(44-y)*scale) for x,y in poly.exterior.coords],fill='#b87333')
   for hole in poly.interiors:d.polygon([(x*scale,(44-y)*scale) for x,y in hole.coords],fill='white')
  image.save(root/f'{st}-{n}.png')
 print(st,'mapped',len(labels),'missing',len(missing),'shorts',len(shorts),'opens',opens,flush=True)
result['limitations']=['ODB polygons approximate arcs at 3 um step; 2 um point matching tolerance.', 'This checks static pad connectivity, not every width/clearance or complete package fit.', 'PTH and board vias modelled as all-copper-layer connections; source board has through vias.']
(root/'results.json').write_text(json.dumps(result,indent=2))

print('Review outputs:', root.resolve())
