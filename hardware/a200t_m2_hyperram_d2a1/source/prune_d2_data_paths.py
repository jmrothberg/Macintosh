"""Discard unused data stubs/loops using the physical shortest-path graph.
Rebuilt copper must pass native connectivity and clearance before acceptance.
"""
from pathlib import Path
import pcbnew as p,json,subprocess,os,shutil,sys
R=Path(__file__).resolve().parents[1];P=Path(sys.argv[1]) if len(sys.argv)>1 else R/'jmr_a200t_hyperram_d2.kicad_pcb'
m={'__file__':str(R/'source/measure_hyperbus.py')}
exec((R/'source/measure_hyperbus.py').read_text().split('data={};')[0],m)
b=m['b']; original=P.read_bytes();shutil.copy2(P,R/'review/before-data-path-pruning.kicad_pcb')
lookup={t.m_Uuid.AsString():t for t in b.GetTracks()};removed=[];log=[]
for net in ['HR_RWDS']+['HR_DQ'+str(i) for i in range(8)]:
 a=next(a for a in b.FindFootprintByReference('U1').Pads() if a.GetNetname()==net)
 z=next(a for a in b.FindFootprintByReference('U6').Pads() if a.GetNetname()==net)
 result=m['measure'](net,a,z);path=result['path'];usedvias={e['uuid'] for e in path if e['layer']==-1}
 for t in list(b.GetTracks()):
  if t.GetNetname()!=net:continue
  if isinstance(t,p.PCB_VIA) and t.m_Uuid.AsString() in usedvias:continue
  b.Remove(t);removed.append(t)
 for e in path:
  if e['layer']==-1 or e['length_mm']<.00001:continue
  t=p.PCB_TRACK(b);t.SetStart(p.VECTOR2I(p.FromMM(e['a'][0]),p.FromMM(e['a'][1])));t.SetEnd(p.VECTOR2I(p.FromMM(e['b'][0]),p.FromMM(e['b'][1])))
  t.SetLayer(e['layer']);t.SetWidth(lookup[e['uuid']].GetWidth());t.SetNet(b.FindNet(net));b.Add(t)
 log.append(dict(net=net,equivalent_outer_mm=result['equivalent_outer_mm'],removed_interior_crossings=result['interior_crossings']))
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b)
subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(R/'review/d2-pruned-drc.json'),str(P)],check=True,stdout=subprocess.DEVNULL)
d=json.loads((R/'review/d2-pruned-drc.json').read_text());errors=[q for q in d['violations'] if q['severity']=='error']
ok=not errors and not d['unconnected_items']
if not ok:P.write_bytes(original)
(R/'review/d2-pruned-paths.json').write_text(json.dumps(dict(accepted=ok,nets=log,errors=errors,unconnected=d['unconnected_items']),indent=2)+'\n')
print('Pruned paths accepted:',ok,flush=True);os._exit(0 if ok else 1)
