"""Independent Gerbonara audit of every native track/via, filled area and drill.
Run with isolated Gerbonara 1.6.3 and the bundled Python 3.12 interpreter.
"""
from pathlib import Path
import json,sys,math,collections,hashlib
from gerbonara import GerberFile,ExcellonFile
from gerbonara.graphic_objects import Line,Arc,Flash,Region
R=Path(__file__).resolve().parents[1];folder=Path(sys.argv[1]);native=json.loads((folder/'native-geometry.json').read_text());errors=[];checks=collections.Counter();files={}
def file_for(layer):
 a=list(folder.glob('*-'+layer.replace('.','_')+'.*'));a=[x for x in a if x.suffix not in ['.svg','.json']];assert len(a)==1,(layer,a);files[layer]=a[0];return GerberFile.open(a[0])
def rnd(pt):return tuple(round(q,6) for q in pt)
def key(a,b,w):return (*sorted([rnd(a),rnd(b)]),round(w,6))
for layer,expected_area in native['filled_zone_area_mm2'].items():
 g=file_for(layer);lines=collections.defaultdict(list);flashes=[];actual_area=0
 for o in g.objects:
  if isinstance(o,Line):lines[key([o.x1,o.y1],[o.x2,o.y2],o.aperture.diameter)].append(o)
  elif isinstance(o,Flash):flashes.append(o)
  elif isinstance(o,Region):
   assert all(a is None for a in o.arc_centers),'Unexpected curved copper region'
   pts=o.outline;actual_area+=(1 if o.polarity_dark else -1)*abs(sum(a[0]*c[1]-a[1]*c[0] for a,c in zip(pts,pts[1:]+pts[:1])))/2
 for t in [t for t in native['tracks'] if t['layer']==layer]:
  matching=[o for o in lines[key(t['a'],t['b'],t['width_mm'])] if o.polarity_dark and o.attrs.get('.N')==(t['net'],)]
  if not matching:errors.append(dict(check='track geometry/net',layer=layer,expected=t))
  checks['tracks']+=1
 for via in native['vias']:
  if layer not in via['diameters_mm']:continue
  x,y=via['position_mm'];diam=via['diameters_mm'][layer]
  matching=[o for o in flashes if abs(o.x-x)<.000002 and abs(o.y-y)<.000002 and abs(getattr(o.aperture,'diameter',-1)-diam)<.000002 and o.attrs.get('.N')==(via['net'],) and o.polarity_dark]
  if not matching:errors.append(dict(check='via annulus/net',layer=layer,expected=via))
  checks['via_layer_flashes']+=1
 tolerance=max(.01,expected_area*.00001)
 if abs(actual_area-expected_area)>tolerance:errors.append(dict(check='total filled copper area',layer=layer,expected_mm2=expected_area,actual_mm2=actual_area,tolerance_mm2=tolerance))
 checks['zone_area_layers']+=1
holes=[]
for path in folder.glob('*.drl'):
 files[path.name]=path;drill=ExcellonFile.open(path)
 for o in drill.objects:
  assert isinstance(o,Flash),'Unexpected routed drill object';holes.append((round(o.x,6),round(o.y,6),round(o.aperture.diameter,6),'-NPTH' not in path.name))
remaining=list(holes);max_drill_axis_error=0
# KiCad's decimal metric Excellon output uses a 0.001 mm coordinate grid.
# Match exact tool diameters/plating and account only for half-grid rounding.
for h in native['holes']:
 x,y=h['position_mm'];diam=round(h['diameter_mm'],6)
 candidates=[(max(abs(q[0]-x),abs(q[1]-y)),i) for i,q in enumerate(remaining) if q[2]==diam and q[3]==h['plated'] and max(abs(q[0]-x),abs(q[1]-y))<=.000501]
 if not candidates:errors.append(dict(check='missing or changed drill',geometry=h));continue
 distance,index=min(candidates);max_drill_axis_error=max(max_drill_axis_error,distance);remaining.pop(index)
for q in remaining:errors.append(dict(check='unexpected drill',geometry=q))
checks['drills']=len(holes)
# The complete routed outline is compared as lines/arcs, not a bounding box.
g=file_for('Edge.Cuts');profile=[o for o in g.objects if isinstance(o,(Line,Arc))];used=set()
for edge in native['edge_profile']:
 match=None
 for i,o in enumerate(profile):
  if i in used or (edge['kind']=='arc')!=isinstance(o,Arc):continue
  if key(edge['a'],edge['b'],edge['width_mm'])!=key([o.x1,o.y1],[o.x2,o.y2],o.aperture.diameter):continue
  if isinstance(o,Arc):
   # Midpoint must lie on this circle and directed sweep.
   cx=o.x1+o.cx;cy=o.y1+o.cy;mx,my=edge['mid'];rr=math.hypot(o.x1-cx,o.y1-cy)
   if abs(math.hypot(mx-cx,my-cy)-rr)>.00001:continue
   start=math.atan2(o.y1-cy,o.x1-cx);end=math.atan2(o.y2-cy,o.x2-cx);mid=math.atan2(my-cy,mx-cx)
   sweep=(start-end)%(2*math.pi) if o.clockwise else (end-start)%(2*math.pi);part=(start-mid)%(2*math.pi) if o.clockwise else (mid-start)%(2*math.pi)
   if part>sweep+.00001:continue
  match=i;break
 if match is None:errors.append(dict(check='routed profile mismatch',expected=edge))
 else:used.add(match)
 checks['profile_elements']+=1
if len(used)!=len(profile):errors.append(dict(check='unexpected profile elements',count=len(profile)-len(used)))
if folder.parent.name=='panel':
 for layer,diameter in [('F.Cu',1),('B.Cu',1),('F.Mask',3),('B.Mask',3)]:
  objects=file_for(layer).objects
  for x,y in [(8,75),(62,75),(62,5)]:
   hits=[o for o in objects if isinstance(o,Flash) and abs(o.x-x)<.000002 and abs(o.y-y)<.000002 and abs(getattr(o.aperture,'diameter',-1)-diameter)<.000002 and o.polarity_dark]
   if len(hits)!=1:errors.append(dict(check='panel fiducial copper/mask',layer=layer,center=[x,y],diameter=diameter,hits=len(hits)))
   checks['panel_fiducial_apertures']+=1
 for layer in ['F.Paste','B.Paste']:
  for o in file_for(layer).objects:
   if isinstance(o,Flash) and any(abs(o.x-x)<.000002 and abs(o.y-y)<.000002 for x,y in [(8,75),(62,75),(62,5)]):errors.append(dict(check='unexpected paste on fiducial',layer=layer))
result=dict(parser='Gerbonara 1.6.3, independent of KiCad',native_board_sha256=native['sha256'],checks=dict(checks),excellon_coordinate_grid_mm=.001,max_drill_coordinate_rounding_mm=max_drill_axis_error,errors=errors,pass_all=not errors,files={k:dict(path=str(v.resolve()),sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in files.items()})
(folder.parent/'fabrication-audit.json').write_text(json.dumps(result,indent=2)+'\n');print(folder.parent.name,dict(checks),'errors',len(errors))
for e in errors[:12]:print(e)
raise SystemExit(bool(errors))
