"""Merge Freerouting incremental SES geometry into its unchanged, locked KiCad base.
Checks positions, units, net names and layer names before adding native copper.
The locked base tracks are not repeated in this Freerouting session format.
"""
from pathlib import Path
import sys,re
import pcbnew as p

from sexpr import parse,child,children
_removed=[]  # Retain SWIG wrappers until the board has been saved.

def merge(board,path):
 s=parse(Path(path).read_text());placement=child(s,'placement');routes=child(s,'routes')
 for section in [placement,routes]:assert child(section,'resolution')[1:]==['um','10']
 refs=[]
 for group in children(placement,'component'):
  for x in children(group,'place'):
   f=board.FindFootprintByReference(x[1]);assert f is not None,x[1];refs.append(x[1]);q=f.GetPosition()
   assert abs(p.ToMM(q.x)-float(x[2])/10000)<1e-5 and abs(p.ToMM(q.y)+float(x[3])/10000)<1e-5,x
   assert x[4]==('back' if f.IsFlipped() else 'front'),x
   expected=(f.GetOrientationDegrees()-(180 if f.IsFlipped() else 0))%360
   assert abs((float(x[5])-expected+180)%360-180)<1e-5,x
 assert set(refs)=={f.GetReference() for f in board.GetFootprints()}
 layers={board.GetLayerName(i):i for i in board.GetEnabledLayers().CuStack()}
 padstacks={x[1]:x for x in children(child(routes,'library_out'),'padstack')}
 staged=[];mm=p.FromMM;point=lambda x,y:p.VECTOR2I(mm(float(x)/10000),mm(-float(y)/10000))
 for n in children(child(routes,'network_out'),'net'):
  net=board.FindNet(n[1]);assert net is not None,n[1]
  for wire in children(n,'wire'):
   q=child(wire,'path');assert q is not None and q[1] in {'F.Cu','In2.Cu','In3.Cu','In4.Cu','In5.Cu','B.Cu'}, 'Router used a reserved plane layer'
   pts=[point(q[i],q[i+1]) for i in range(3,len(q),2)]
   for a,b in zip(pts,pts[1:]):
    if a==b:continue
    t=p.PCB_TRACK(board);t.SetStart(a);t.SetEnd(b);t.SetWidth(mm(float(q[2])/10000));t.SetLayer(layers[q[1]]);t.SetNetCode(net.GetNetCode());staged.append(t)
  for via in children(n,'via'):
   ps=padstacks[via[1]];circles=[child(shape,'circle') for shape in children(ps,'shape')];assert len(circles)==8
   assert {c[1] for c in circles}==set(layers)
   dia={float(c[2])/10000 for c in circles};assert len(dia)==1
   drill=re.search(r':([0-9]+)_um$',via[1]);assert drill is not None
   t=p.PCB_VIA(board);t.SetPosition(point(via[2],via[3]));t.SetWidth(mm(dia.pop()));t.SetDrill(mm(float(drill.group(1))/1000));t.SetLayerPair(p.F_Cu,p.B_Cu);t.SetViaType(p.VIATYPE_THROUGH);t.SetNetCode(net.GetNetCode());staged.append(t)
 # SES replaces editable routing and omits the locked escape/power geometry.
 # Retaining earlier editable routes would duplicate vias and stale trace paths.
 for old in list(board.GetTracks()):
  if not old.IsLocked():board.Remove(old);_removed.append(old)
 for t in staged:board.Add(t)
 print('Merged incremental router geometry:',len(staged),'tracks/vias; retained locked base')

if __name__=="__main__":
 r=Path(__file__).resolve().parents[1]
 b=p.LoadBoard(str(r/"review/pre-route.kicad_pcb"))
 merge(b,sys.argv[1])
 b.BuildConnectivity();filler=p.ZONE_FILLER(b);filler.Fill(b.Zones())
 p.SaveBoard(str(r/"jmr_a200t_hyperram_d1.kicad_pcb"),b)
