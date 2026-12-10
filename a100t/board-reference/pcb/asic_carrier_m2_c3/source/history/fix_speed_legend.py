"""Make silkscreen shunt graphics match JP2=SEL0, JP3=SEL1 in the 25MHz ASIC."""
from pathlib import Path
import pcbnew as p,shutil
R=Path(__file__).resolve().parents[1];path=R/'jmr_carrier_c3.kicad_pcb';b=p.LoadBoard(str(path));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));keep=[]
for t in b.GetDrawings():
 if isinstance(t,p.PCB_SHAPE) and t.GetLayer()==p.F_SilkS and t.GetShape()==p.SHAPE_T_SEGMENT:
  a=t.GetStart()
  if 27<=p.ToMM(a.x)<=37 and 81<=p.ToMM(a.y)<=91:keep.append(t)
for t in keep:b.Remove(t)
for row,(j2,j3) in enumerate([(0,0),(1,0),(0,1),(1,1)]):
 y=82+row*2.5
 for x,on in [(28,j2),(34,j3)]:
  if on:
   pts=[(x-.6,y-.65),(x+2.6,y-.65),(x+2.6,y+.65),(x-.6,y+.65),(x-.6,y-.65)]
   for a,c in zip(pts,pts[1:]):
    t=p.PCB_SHAPE(b);t.SetShape(p.SHAPE_T_SEGMENT);t.SetStart(v(*a));t.SetEnd(v(*c));t.SetLayer(p.F_SilkS);t.SetWidth(mm(.15));b.Add(t)
f=next(x for x in b.GetFootprints() if x.GetReference()=='J7');f.Models().clear();shutil.copy2(R/'review/populated-render/models/gpio.wrl',R/'library/3dmodels/JMR_Visual/gpio.wrl');m=p.FP_3DMODEL();m.m_Filename='${KIPRJMOD}/library/3dmodels/JMR_Visual/gpio.wrl';f.Add3DModel(m)
p.SaveBoard(str(path),b)
