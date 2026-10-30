from pathlib import Path
import pcbnew as p,json,math,hashlib
r=Path('hardware/a200t_m2_hyperram_d2');board=r/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(board));polys={l:[z.GetFilledPolysList(l) for z in b.Zones() if z.GetNetname()=='GND' and z.IsOnLayer(l)] for l in [4,14]};nets={t.GetNetname() for t in b.GetTracks() if t.GetNetname().startswith('HR_')};out={}
for net in sorted(nets):
 n=0;missing=[];length=0;inner=0
 for t in b.GetTracks():
  if t.GetNetname()!=net or isinstance(t,p.PCB_VIA):continue
  L=p.ToMM(t.GetLength());layer=t.GetLayer()
  if layer not in [0,2]:inner+=L;continue
  ref=4 if layer==0 else 14;a=t.GetStart();c=t.GetEnd();steps=max(1,math.ceil(L/.025));bad=0
  for i in range(steps):
   f=(i+.5)/steps;q=p.VECTOR2I(round(a.x+f*(c.x-a.x)),round(a.y+f*(c.y-a.y)));n+=1
   if not any(poly.Contains(q) for poly in polys[ref]):bad+=1
  if bad:missing.append({'uuid':t.m_Uuid.AsString(),'layer':b.GetLayerName(layer),'missing_centerline_mm':L*bad/steps,'start':[p.ToMM(a.x),p.ToMM(a.y)],'end':[p.ToMM(c.x),p.ToMM(c.y)]})
  length+=L
 out[net]={'outer_length_mm':length,'inner_length_mm':inner,'samples':n,'missing_reference_centerline_mm':sum(x['missing_centerline_mm'] for x in missing),'segments_with_reference_gaps':missing}
res={'board_sha256':hashlib.sha256(board.read_bytes()).hexdigest(),'method':'Sample outer track centerline at <=0.025 mm against actual filled GND polygons on L2/L7. Includes via antipads. Does not model fringe fields, return-current detours, coupling or analog SI. Inner controls reported separately.','signals':out}
(r/'review/return-plane-screen.json').write_text(json.dumps(res,indent=2)+'\n')
for net,x in out.items():print(net,'outer',round(x['outer_length_mm'],3),'inner',round(x['inner_length_mm'],3),'no GND below',round(x['missing_reference_centerline_mm'],3))
