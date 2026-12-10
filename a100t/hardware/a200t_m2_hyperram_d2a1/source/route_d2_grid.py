"""Conservative grid escape/connection helper; every result must pass native DRC.
Consumes extracted PCB obstacles. Does not replace KiCad's geometry verification.
"""
import json,sys,math,heapq,os
import numpy as np
from PIL import Image,ImageDraw
g=json.load(open(sys.argv[1]));net=sys.argv[2]
start=list(map(float,sys.argv[3:5]));end=list(map(float,sys.argv[5:7]));outfile=sys.argv[7];end_layer=int(sys.argv[8]) if len(sys.argv)>8 else 0;start_layer=int(sys.argv[9]) if len(sys.argv)>9 else 0
width=float(sys.argv[10]) if len(sys.argv)>10 else .15
step=float(os.environ.get('JMR_ROUTE_GRID','.025'));outline=next(item for item in g if item['kind']=='outline')['points'];ox=min(x for x,y in outline);oy=min(y for x,y in outline);W=round((max(x for x,y in outline)-ox)/step)+1;H=round((max(y for x,y in outline)-oy)/step)+1
def xy(x,y):return ((x-ox)/step,(y-oy)/step)
def point(p):return tuple(int(round(v)) for v in xy(*p))
def world(p):return [round(ox+p[0]*step,5),round(oy+p[1]*step,5)]
def obstacle_grid(layer,radius):
 outline=next(item for item in g if item['kind']=='outline')
 im=Image.new('1',(W,H),1);d=ImageDraw.Draw(im);boundary=[xy(*q) for q in outline['points']]
 d.polygon(boundary,fill=0)
 er=.22+max(0,radius-.1)
 d.line(boundary+[boundary[0]],fill=1,width=math.ceil(2*er/step))
 for px,py in boundary:
  rr=er/step;d.ellipse([px-rr,py-rr,px+rr,py+rr],fill=1)
 for item in g:
  if item['kind']=='outline':continue
  if item['net']==net:
   if layer=='all' and item.get('via'):
    x,y=item['a'];r=.44
    xa,ya=xy(x-r,y-r);xb,yb=xy(x+r,y+r);d.ellipse([xa,ya,xb,yb],fill=1)
   continue
  if layer!='all' and layer not in item['layers']:continue
  if item['kind']=='keepout':
   x0,y0,x1,y1=item['box'];kr=max(0,radius-.10);d.rectangle([xy(x0-kr,y0-kr),xy(x1+kr,y1+kr)],fill=1);continue
  if item['kind']=='pad':
   x,y=item['pos'];sx,sy=item['size'];ang=math.radians(-item['angle']);pr=radius+(.11 if item.get('npth') else 0)
   if item.get('polygons'):
    for polygon in item['polygons']:
     pts=[xy(*q) for q in polygon];d.polygon(pts,fill=1);d.line(pts+[pts[0]],fill=1,width=math.ceil(2*pr/step))
     for px,py in pts:
      rr=pr/step;d.ellipse([px-rr,py-rr,px+rr,py+rr],fill=1)
   elif item.get('circle'):
    r=max(sx,sy)/2+pr;a,b=xy(x-r,y-r);c,e=xy(x+r,y+r);d.ellipse([a,b,c,e],fill=1)
   else:
    sx=sx/2+pr;sy=sy/2+pr
    pts=[xy(x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang)) for a,b in [(-sx,-sy),(sx,-sy),(sx,sy),(-sx,sy)]]
    d.rectangle([math.ceil(min(a for a,b in pts)),math.ceil(min(b for a,b in pts)),math.floor(max(a for a,b in pts)),math.floor(max(b for a,b in pts))],fill=1)
  else:
   a=item['a'];b=item['b'];r=item['width']/2+radius+float(os.environ.get('JMR_RASTER_EXTRA','.0'))
   if item.get('via'):
    # Hole-to-copper is a distinct native constraint, not a blanket copper
    # inflation that would close valid 0.10 mm escape channels.
    drill=item.get('drill',.2)
    r=max(r,(.200 if layer=='all' else width/2)+.25+drill/2+.01)
   d.line([xy(*a),xy(*b)],fill=1,width=math.ceil(2*r/step))
   for x,y in [a,b]:
    xa,ya=xy(x-r,y-r);xb,yb=xy(x+r,y+r);d.ellipse([xa,ya,xb,yb],fill=1)
 return np.array(im,dtype=np.bool_)
# Four signal layers; power planes are not used as routing channels.
margin=float(os.environ.get('JMR_ROUTE_MARGIN','.025'))
layers=[4,14,0,6,12,2] if os.environ.get('JMR_GROUND_ROUTES') else [0,6,12,2,8,10] if os.environ.get('JMR_MIXED_POWER_LAYERS') else [0,6,12,2];grids=[obstacle_grid(l,.10+width/2+margin) for l in layers]
if os.environ.get('JMR_ROUTING_LAYERS'):
 layers=list(map(int,os.environ['JMR_ROUTING_LAYERS'].split(',')));grids=[obstacle_grid(l,.10+width/2+margin) for l in layers]
vgrid=obstacle_grid('all',max(.10+.200,.25+.10)+margin)
anchors=json.load(open(sys.argv[11])) if len(sys.argv)>11 else {'starts':[[*start,start_layer]],'ends':[[*end,end_layer]]}
if os.environ.get('JMR_AVOID_SAME_NET'):
 def same_net_mask(layer,radius):
  im=Image.new('1',(W,H),0);d=ImageDraw.Draw(im)
  for item in g:
   if item.get('net')!=net or (layer!='all' and layer not in item['layers']):continue
   if item['kind']=='track':
    rr=item['width']/2+radius;a=item['a'];b=item['b']
    d.line([xy(*a),xy(*b)],fill=1,width=math.ceil(2*rr/step))
    for x,y in [a,b]:d.ellipse([*xy(x-rr,y-rr),*xy(x+rr,y+rr)],fill=1)
   elif item['kind']=='pad':
    x,y=item['pos'];rr=max(item['size'])/2+radius
    d.ellipse([*xy(x-rr,y-rr),*xy(x+rr,y+rr)],fill=1)
  # Permit the two deliberate joints only. Other same-net copper remains
  # an obstacle so a return leg cannot silently short its length detour.
  for x,y in [start,end]:d.ellipse([*xy(x-.65,y-.65),*xy(x+.65,y+.65)],fill=0)
  return np.array(im,dtype=np.bool_)
 for k,l in enumerate(layers):grids[k]|=same_net_mask(l,.10+width/2)
 vgrid|=same_net_mask('all',.35)
def candidates(aa):
 result={}
 for wx,wy,layer in aa:
  xx,yy=point([wx,wy])
  if not (0<=xx<W and 0<=yy<H):continue
  for k in (range(len(layers)) if layer==-1 else [layers.index(layer)]):
   if not grids[k][yy,xx]:result[(xx,yy,k)]=[wx,wy]
 return result
starts=candidates(anchors['starts']);targets=candidates(anchors['ends'])
# Search outward from the smaller copper component to reject enclosed pads quickly.
if len(starts)>len(targets):starts,targets=targets,starts
if not starts or not targets:
 print('blocked endpoint',net,'available anchors',len(starts),len(targets));sys.exit(2)
# Native search uses the same conservative raster; KiCad still accepts/rejects copper.
import subprocess,tempfile,struct
from pathlib import Path
source=Path(__file__).with_name('grid_search.cpp');binary=Path('/tmp/jmr-a200t-hyperram-grid-search')
if not binary.exists() or binary.stat().st_mtime<source.stat().st_mtime:
 subprocess.run(['g++','-O3','-std=c++17',str(source),'-o',str(binary)],check=True)
with tempfile.TemporaryDirectory(prefix='d1-grid-') as td:
 inp=Path(td)/'grid.bin';res=Path(td)/'path.json'
 with inp.open('wb') as f:
  f.write(struct.pack('<5i',W,H,len(starts),len(targets),len(layers)))
  for q in list(starts)+list(targets):f.write(struct.pack('<3i',*q))
  for grid in grids+[vgrid]:f.write(grid.astype(np.uint8).tobytes())
 result=subprocess.run([str(binary),str(inp),str(res),os.environ.get('JMR_ROUTE_WEIGHT','1.5')])
 if not res.exists():print('Search process failed',result.returncode);sys.exit(3)
 data=json.loads(res.read_text());expanded=data['expanded'];path=data['path']
 if not path:
  print('NO PATH',net,'expanded',expanded,'visited',[(layers[k],world(q[:2]),world(q[2:])) for k,q in enumerate(data['visited_bounds']) if q[2]>=0]);sys.exit(3)
# Remove intermediate collinear grid vertices.
out=[path[0]]
for i in range(1,len(path)-1):
 a=path[i-1];b=path[i];c=path[i+1]
 if (b[0]-a[0],b[1]-a[1],b[2]-a[2])!=(c[0]-b[0],c[1]-b[1],c[2]-b[2]):out.append(b)
out.append(path[-1])
result={'net':net,'points':[[*world(p),layers[p[2]]] for p in out],'start':starts[tuple(path[0])],'end':targets[tuple(path[-1])],'expanded':expanded}
json.dump(result,open(outfile,'w'));print('ROUTED',net,len(out),'vertices',expanded,'expanded')
