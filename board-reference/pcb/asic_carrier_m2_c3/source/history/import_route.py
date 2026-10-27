"""Import a routing session and apply identical, explicit native KiCad rules."""
from pathlib import Path
import sys,json,shutil
import pcbnew as p
r=Path(__file__).resolve().parents[1];work=r/'review/routing'
ses=Path(sys.argv[1]);out=Path(sys.argv[2])
b=p.LoadBoard(str(Path(sys.argv[3]) if len(sys.argv)>3 else work/'pre-route.kicad_pcb'))
assert p.ImportSpecctraSES(b,str(ses))
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(out),b)
project=json.loads((r/'jmr_carrier_c2.kicad_pro').read_text())
ns=project['net_settings'];base=ns['classes'][0]
base.update(clearance=.15,track_width=.2,via_diameter=.6,via_drill=.3)
ns['classes']=[base]
groups={'Power5V':(['V5','V5_FUSED','VBUS_IN','KB_5V'],.6),'PowerRails':(['VDD_CORE','VCORE_REG','VDD_IO','ISO_3V3','ISO_5V'],.3)}
ns['netclass_patterns']=[]
for name,(nets,width) in groups.items():
 cls=base.copy();cls.update(name=name,track_width=width);ns['classes'].append(cls)
 ns['netclass_patterns'] += [{'netclass':name,'pattern':n} for n in nets]
project['board']['design_settings']['rules'].update(min_clearance=.15,min_track_width=.15,min_via_diameter=.4,min_via_annular_width=.1,min_through_hole_diameter=.2,min_hole_clearance=.2,min_hole_to_hole=.25,min_copper_edge_clearance=.3)
out.with_suffix('.kicad_pro').write_text(json.dumps(project,indent=2)+'\n')
counts={}
for t in b.GetTracks():
 key='VIA' if isinstance(t,p.PCB_VIA) else b.GetLayerName(t.GetLayer());counts[key]=counts.get(key,0)+1
print(json.dumps(counts))
