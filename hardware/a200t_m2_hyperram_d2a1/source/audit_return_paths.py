"""Screen actual filled reference polygons and local ground stitching; not analog SI."""
from pathlib import Path
import pcbnew as p,math,json,hashlib,runpy,sys
r=Path(__file__).resolve().parents[1];f=r/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(f));polys={l:[z.GetFilledPolysList(l) for z in b.Zones() if z.GetNetname()=='GND' and z.IsOnLayer(l)] for l in [4,14]};xy=lambda q:(p.ToMM(q.x),p.ToMM(q.y));vias=[t for t in b.GetTracks() if isinstance(t,p.PCB_VIA)];grounds=[xy(t.GetPosition()) for t in vias if t.GetNetname()=='GND'];non_ground=[(xy(t.GetPosition()),p.ToMM(t.GetWidth(0))/2+.16) for t in vias if t.GetNetname()!='GND']
for fp in b.GetFootprints():
 for pad in fp.Pads():
  if pad.GetAttribute()==p.PAD_ATTRIB_PTH and pad.GetNetname()!='GND':non_ground.append((xy(pad.GetPosition()),max(xy(pad.GetSize()))/2+.16))
sys.argv=[str(r/'source/measure_hyperbus.py'),str(f)];measure=runpy.run_path(sys.argv[0]);paths=measure['data'];paths={n:q for n,q in paths.items() if 'path' in q}|{n+'_'+part:q[part] for n,q in paths.items() if 'source' in q for part in ['source','load']}
for net in ['HR_CS_N','HR_RESET_N']:
 a=next(q for q in measure['b'].FindFootprintByReference('U1').Pads() if q.GetNetname()==net);c=next(q for q in measure['b'].FindFootprintByReference('U6').Pads() if q.GetNetname()==net);paths[net]=measure['measure'](net,a,c)
out={};unexplained=[]
for net,data in paths.items():
 run=0;maxrun=0;gaps=0;priorlayer=None
 for e in data['path']:
  layer=e['layer']
  if layer not in [0,2]:maxrun=max(run,maxrun);run=0;priorlayer=layer;continue
  if layer!=priorlayer:maxrun=max(run,maxrun);run=0
  priorlayer=layer;a,c=e['a'],e['b'];L=math.dist(a[:2],c[:2]);n=max(1,math.ceil(L/.01));ref=4 if layer==0 else 14
  for k in range(n):
   frac=(k+.5)/n;x=a[0]+frac*(c[0]-a[0]);y=a[1]+frac*(c[1]-a[1]);pt=p.VECTOR2I(p.FromMM(x),p.FromMM(y))
   if any(poly.Contains(pt) for poly in polys[ref]):maxrun=max(run,maxrun);run=0
   else:
    gaps+=L/n;run+=L/n
    if not any(math.dist((x,y),pos)<=rad for pos,rad in non_ground):unexplained.append(dict(net=net,x=x,y=y,layer=layer))
 maxrun=max(run,maxrun);out[net]=dict(total_antipad_gap_mm=gaps,longest_contiguous_reference_gap_mm=maxrun)
trans=[]
for t in vias:
 if t.GetNetname().startswith('HR_') and t.GetNetname()!='HR_1V8':
  pos=xy(t.GetPosition());d,ground=min((math.dist(pos,g),g) for g in grounds);trans.append(dict(net=t.GetNetname(),position=pos,nearest_ground_via=ground,distance_mm=d))
res=dict(board_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),method='Samples actual filled GND polygons on L2/L7 at <=0.01 mm along connected memory paths; classifies missing samples against actual foreign via/PTH antipads. Ground stitching measured in XY. Includes normal launch antipads; not an electromagnetic simulation.',signals=out,transitions=trans,unexplained_reference_gap_samples=unexplained,max_ground_transition_distance_mm=max(t['distance_mm'] for t in trans),limits='No analog crosstalk, package or PDN simulation. No hardware eye or TDR measurement. Local ground vias and continuous reference planes are design review evidence, not a measured waveform guarantee.')
(r/'review/return-path-audit.json').write_text(json.dumps(res,indent=2)+'\n');print('Unexplained samples',len(unexplained),'max ground distance',res['max_ground_transition_distance_mm']);print({n:round(d['longest_contiguous_reference_gap_mm'],3) for n,d in out.items()})
