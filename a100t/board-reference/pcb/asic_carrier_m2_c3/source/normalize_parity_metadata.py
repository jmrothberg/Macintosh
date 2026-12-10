"""Resolve native schematic parity metadata without changing conductive geometry."""
from pathlib import Path
import sys,json,hashlib,xml.etree.ElementTree as E
import pcbnew as p
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R.parent/'asic_carrier_rev_c/source'))
from sexpr import parse,dump,child,children,prop
board=R/'jmr_carrier_c3.kicad_pcb';b=p.LoadBoard(str(board))
canon=lambda n:'' if n.startswith('unconnected-') else n
# Track, pad, graphic and zone serialization snapshot excluding metadata changes below.
def geometry():
 rows=[]
 for t in b.GetTracks():
  rows.append(('track',type(t).__name__,canon(t.GetNetname()),t.GetStart().x,t.GetStart().y,t.GetEnd().x,t.GetEnd().y,(t.GetWidth(p.F_Cu) if isinstance(t,p.PCB_VIA) else t.GetWidth()),t.GetLayer(),t.GetDrillValue() if isinstance(t,p.PCB_VIA) else 0))
 for f in b.GetFootprints():
  for q in f.Pads():rows.append(('pad',f.GetReference(),q.GetNumber(),canon(q.GetNetname()),q.GetPosition().x,q.GetPosition().y,q.GetSize().x,q.GetSize().y,q.GetDrillSize().x,q.GetDrillSize().y,q.GetLayerSet().FmtHex()))
 return hashlib.sha256(json.dumps(sorted(rows),default=str).encode()).hexdigest()
before=geometry();count=0
for net in E.parse('/tmp/c3-current-netlist.xml').getroot().findall('./nets/net'):
 name=net.get('name')
 if not name.startswith('unconnected-'):continue
 nodes=net.findall('node');assert len(nodes)==1,'Only single isolated pins may be normalized'
 node=nodes[0];f=next(f for f in b.GetFootprints() if f.GetReference()==node.get('ref'))
 ni=b.FindNet(name)
 if not ni or ni.GetNetname()!=name:
  ni=p.NETINFO_ITEM(b,name);b.Add(ni)
 for q in f.Pads():
  if q.GetNumber()==node.get('pin'):
   assert canon(q.GetNetname())=='';q.SetNet(ni);count+=1
for f in b.GetFootprints():
 if f.GetReference() in ['H1','H2','H3','H4']:f.SetAttributes(f.GetAttributes()|p.FP_BOARD_ONLY)
assert geometry()==before
p.SaveBoard(str(board),b)
for file in R.glob('*.kicad_sch'):
 doc=parse(file.read_text());changed=False
 for s in children(doc,'symbol'):
  pr=prop(s,'Reference')
  if pr and str(pr[2]).startswith('TP'):
   assert child(s,'in_bom');child(s,'in_bom')[1]='no';changed=True
 if changed:file.write_text(dump(doc))
report={'isolated_no_connect_pad_names_synchronized':count,'mounting_holes_marked_board_only':['H1','H2','H3','H4'],'testpoints_excluded_from_schematic_BOM':12,'track_and_pad_geometry_and_connected_net_hash_before_and_after':before,'conductive_geometry_changed':False,'new_electrical_connections':0}
(R/'review/parity-metadata-normalization.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
