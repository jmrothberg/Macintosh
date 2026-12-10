"""Portable populated models, readable silk and component placement metadata."""
from pathlib import Path
import pcbnew as p,json,sys
R=Path(__file__).resolve().parents[1];path=Path(sys.argv[1]) if len(sys.argv)>1 else R/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(path));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
coverage={x['reference']:x['models'] for x in json.loads((R/'renders/model-coverage.json').read_text())}
template=p.LoadBoard(str(R/'renders/M2_A200T_64MB.kicad_pcb'));model_sources={f.GetReference():list(f.Models()) for f in template.GetFootprints()}
parts=json.loads((R/'source/components.json').read_text());by={x['ref']:x for x in parts}
for f in b.GetFootprints():
 names=coverage.get(f.GetReference(),[]);models=model_sources.get(f.GetReference(),[]);assert len(names)==len(models),(f.GetReference(),names,len(models));f.Models().clear()
 for name,model in zip(names,models):
  assert (R/'library/3dmodels'/name).exists();model.m_Filename='${KIPRJMOD}/library/3dmodels/'+name;f.Add3DModel(model)
 if f.GetReference() in by:
  c=by[f.GetReference()];c['lcsc']='';f.SetField('LCSC','');f.GetField('LCSC').SetVisible(False);c['xy']=[p.ToMM(z) for z in f.GetPosition()];c['angle']=f.GetOrientationDegrees();c['side']='B' if f.IsFlipped() else 'F'
labels=[]
for t in b.GetDrawings():
 if not isinstance(t,p.PCB_TEXT):continue
 text=t.GetText();x,y=[p.ToMM(z) for z in t.GetPosition()]
 if text=='3.3V ONLY':t.SetPosition(v(-1.2,-8.1));t.SetTextSize(v(.8,.8));t.SetTextThickness(mm(.15))
 if text=='64 MiB HyperRAM':t.SetPosition(v(34,20.2));t.SetTextSize(v(.8,.8));t.SetTextThickness(mm(.15))
 if x==24 and len(text)>1 and text[0] in '123456':
  t.SetPosition(v(21.3,y));t.SetText(text[0]);t.SetTextSize(v(.8,.8));t.SetTextThickness(mm(.15));labels.append((text,y))
for text,y in labels:
 t=p.PCB_TEXT(b);t.SetText(text);t.SetPosition(v(23.5,y));t.SetTextSize(v(.8,.8));t.SetTextThickness(mm(.15));t.SetLayer(p.B_SilkS);t.SetMirrored(True);b.Add(t)
if labels:
 t=p.PCB_TEXT(b);t.SetText('JTAG');t.SetPosition(v(23.5,-6.8));t.SetTextSize(v(.8,.8));t.SetTextThickness(mm(.15));t.SetLayer(p.F_SilkS);b.Add(t)
b.GetTitleBlock().SetTitle('M2_A200T_64MB');b.GetTitleBlock().SetRevision('D1');b.GetTitleBlock().SetDate('2026-10-27');b.GetDesignSettings().SetAuxOrigin(v(-5,44));b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());pr=path.with_suffix('.kicad_pro').read_bytes();p.SaveBoard(str(path),b);path.with_suffix('.kicad_pro').write_bytes(pr)
(R/'source/components.json').write_text(json.dumps(parts,indent=2)+'\n')
print('Portable models, silk and as-placed source metadata updated',flush=True)
import os;os._exit(0)
