"""Apply user-requested silkscreen branding without changing copper or placement."""
from pathlib import Path
import pcbnew as p
R=Path(__file__).resolve().parents[1]; path=R/'jmr_carrier_c2.kicad_pcb'
b=p.LoadBoard(str(path)); mm=p.FromMM
drawings=list(b.GetDrawings())
labels={"JMR's TRS-80":(151,124.3,1.5),"BASIC-NATIVE Computer":(151,127,1.3),'© 2026 JMR':(151,130,.95),'KEYBOARD JTAG - 3.3V':(38,129.5,.85)}
for i,name in enumerate(['3V3 REF','GND','TCK','TMS','TDI','TDO']):
 labels[f'{i+1} {name}']=(23.5,115.4+1.8*i,.8)
for t in drawings:
 if isinstance(t,p.PCB_TEXT):
  if t.GetText()=='CHIPFOUNDRY ASIC CARD':t.SetText("JMR's BASIC-NATIVE CPU")
  if t.GetText() in labels or (t.GetText() in ['1','2','3','4','5','6'] and abs(p.ToMM(t.GetPosition().y)-117.1)<.01):b.Remove(t)
for text,(x,y,size) in labels.items():
 t=p.PCB_TEXT(b);t.SetText(text);t.SetLayer(p.F_SilkS);t.SetTextSize(p.VECTOR2I(mm(size),mm(size)));t.SetTextThickness(mm(.15));t.SetPosition(p.VECTOR2I(mm(x),mm(y)));b.Add(t)
for i in range(6):
 t=p.PCB_TEXT(b);t.SetText(str(i+1));t.SetLayer(p.F_SilkS);t.SetTextSize(p.VECTOR2I(mm(.8),mm(.8)));t.SetTextThickness(mm(.12));t.SetPosition(p.VECTOR2I(mm(32+2.54*i),mm(117.1)));b.Add(t)
p.SaveBoard(str(path),b)
