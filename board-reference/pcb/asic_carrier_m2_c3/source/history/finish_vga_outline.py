"""Update non-copper VGA assembly envelope from ASS 4897 CO rev14 page 3."""
from pathlib import Path
import sys,shutil
import pcbnew as p
path=Path(sys.argv[1]);project=path.with_suffix('.kicad_pro');saved=project.read_bytes() if project.exists() else None
b=p.LoadBoard(str(path));f=next(x for x in b.GetFootprints() if x.GetReference()=='J3')
items=[x for x in f.GraphicalItems() if isinstance(x,p.PCB_SHAPE) and x.GetLayer() in [p.F_Fab,p.F_CrtYd,p.F_SilkS]]
for x in items:f.Remove(x)
# Overall width A=30.81, depth=21.9; shell projection=5.8 beyond PCB edge.
# Coordinates transformed for the fixed board pose, orientation=180 deg.
assert abs(f.GetOrientationDegrees()-180)<.01
cx=p.ToMM(f.GetPosition().x);cy=p.ToMM(f.GetPosition().y)
def line(a,c,layer,width):
 s=p.PCB_SHAPE(f);s.SetShape(p.SHAPE_T_SEGMENT);s.SetLayer(layer);s.SetWidth(p.FromMM(width));s.SetStart(p.VECTOR2I(p.FromMM(cx-a[0]),p.FromMM(cy-a[1])));s.SetEnd(p.VECTOR2I(p.FromMM(cx-c[0]),p.FromMM(cy-c[1])));f.Add(s)
def rect(x0,y0,x1,y1,layer,width):
 pts=[(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)]
 for a,c in zip(pts,pts[1:]):line(a,c,layer,width)
rect(-19.715,-2.13,11.095,19.77,p.F_Fab,.1)
rect(-20.215,-2.63,11.595,20.27,p.F_CrtYd,.05)
line((-19.715,13.97),(11.095,13.97),p.F_Fab,.1)
# Silkscreen only on the PCB side, outside signal/mounting pads.
line((-19.965,-2.38),(11.345,-2.38),p.F_SilkS,.12)
p.SaveBoard(str(path),b)
if saved:project.write_bytes(saved)
print('Updated VGA envelope; copper unchanged')
