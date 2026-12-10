"""Apply release naming, metadata and model paths without changing electrical nets."""
from pathlib import Path
import pcbnew as p,json
R=Path(__file__).resolve().parents[1];old=R/'jmr_carrier_c2.kicad_pcb';new=R/'jmr_carrier_c3.kicad_pcb'
b=p.LoadBoard(str(old if old.exists() else new));tb=b.GetTitleBlock();tb.SetRevision('C3');tb.SetDate('2026-09-09');b.SetTitleBlock(tb)
if not any(isinstance(t,p.PCB_TEXT) and t.GetText()=='ASIC ONLY / C3' for t in b.GetDrawings()):
 t=p.PCB_TEXT(b);t.SetText('ASIC ONLY / C3');t.SetPosition(p.VECTOR2I(p.FromMM(151),p.FromMM(121.5)));t.SetTextSize(p.VECTOR2I(p.FromMM(.85),p.FromMM(.85)));t.SetTextThickness(p.FromMM(.13));t.SetLayer(p.F_SilkS);b.Add(t)
cs=json.loads((R/'source/selected-parts.json').read_text());by={c['ref']:c for c in cs};missing=[]
for f in b.GetFootprints():
 c=by.get(f.GetReference())
 if c:
  c['xy']=[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)];c['angle']=f.GetOrientationDegrees();f.SetValue(c['value']);f.SetDNP(bool(c.get('dnp')))
  for key,val in [('MPN',c['mpn']),('Manufacturer',c['manufacturer']),('LCSC',c['lcsc'])]:
   field=f.GetFieldByName(key)
   if field:field.SetText(val)
 for m in f.Models():
  path=m.m_Filename
  for prefix in ['${KICAD9_3DMODEL_DIR}','${KICAD8_3DMODEL_DIR}']:
   if path.startswith(prefix):
    local=R/'library/3dmodels'/path.removeprefix(prefix+'/')
    if local.exists():m.m_Filename='${KIPRJMOD}/library/3dmodels/'+path.removeprefix(prefix+'/')
  if not Path(m.m_Filename.replace('${KIPRJMOD}',str(R))).exists():missing.append({'ref':f.GetReference(),'model':m.m_Filename})
p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(new),b)
for name in ['selected-parts.json','components.json']:(R/'source'/name).write_text(json.dumps(cs,indent=2)+'\n')
for ext in ['kicad_sch','kicad_pro']:
 src=R/('jmr_carrier_c2.'+ext);dst=R/('jmr_carrier_c3.'+ext)
 if src.exists():src.rename(dst)
for f in R.glob('*.kicad_sch'):
 s=f.read_text().replace('jmr_carrier_c2','jmr_carrier_c3').replace('C3 REVIEW','C3').replace('C3 WORKING','C3');f.write_text(s)
if old.exists():old.unlink()
for ext in ['kicad_prl','kicad_pro']:
 f=R/('jmr_carrier_c2.'+ext)
 if f.exists():f.unlink()
(R/'review/model-path-audit.json').write_text(json.dumps({'unresolved_models':missing},indent=2))
print('Final stem',new,'unresolved models',len(missing))
