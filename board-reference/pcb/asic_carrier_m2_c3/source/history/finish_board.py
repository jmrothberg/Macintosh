"""Non-routing finishing: shared fabrication origin and readable status labels."""
from pathlib import Path
import sys
import pcbnew as p
path=Path(sys.argv[1]);pro=path.with_suffix('.kicad_pro');saved=pro.read_bytes() if pro.exists() else None
b=p.LoadBoard(str(path));mm=p.FromMM
b.GetDesignSettings().SetAuxOrigin(p.VECTOR2I(mm(18),mm(132)))
fs={f.GetReference():f for f in b.GetFootprints()}
existing={t.GetText() for t in b.GetDrawings() if isinstance(t,p.PCB_TEXT)}
for ref,label in [('D5','RUN'),('D6','HALT'),('D7','TRAP')]:
 if label in existing:continue
 pos=fs[ref].GetPosition();t=p.PCB_TEXT(b);t.SetText(label);t.SetTextSize(p.VECTOR2I(mm(.8),mm(.8)));t.SetTextThickness(mm(.13));t.SetLayer(p.F_SilkS);t.SetPosition(p.VECTOR2I(pos.x,pos.y+mm(2.2)));b.Add(t)
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA) and t.GetNetname()=='GND' and abs(p.ToMM(t.GetPosition().x)-40)<.001 and abs(p.ToMM(t.GetPosition().y)-101)<.001:
  t.SetWidth(mm(.6));t.SetDrill(mm(.3))
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(path),b)
if saved:pro.write_bytes(saved)
print('Origin at lower-left; status labels added; U3 thermal via 0.6/0.3 mm')
