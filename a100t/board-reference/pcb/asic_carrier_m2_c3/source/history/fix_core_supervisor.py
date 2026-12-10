"""C3 threshold tolerance correction; no pin-contract or routing change."""
from pathlib import Path
import json,sys
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R.parent/'asic_carrier_rev_c/source'))
from sexpr import parse,dump,child,children,prop,Q
cs=json.loads((R/'source/selected-parts.json').read_text());by={c['ref']:c for c in cs}
for ref in ['U6','U25']:
 by[ref].update(value='TPS3808G18DBVR',mpn='TPS3808G18DBVR',lcsc='C129330',note='Fixed 1.67V nominal threshold for 1.8V rail; no external divider.')
for ref in ['R8','R96']:
 for key in ['value','mpn','manufacturer','lcsc']:by[ref][key]=by['R3'][key]
 by[ref]['note']='0 ohm: direct core-rail sense for TPS3808G18.'
for ref in ['R9','R97']:by[ref].update(dnp=True,note='DO NOT FIT. Divider removed for fixed-threshold supervisor.')
for name in ['components.json','selected-parts.json']:(R/'source'/name).write_text(json.dumps(cs,indent=2)+'\n')
for file in R.glob('*.kicad_sch'):
 doc=parse(file.read_text())
 for symbol in children(doc,'symbol'):
  pr=prop(symbol,'Reference');ref=pr[2] if pr else None;c=by.get(ref)
  if not c:continue
  for field,key in [('Value','value'),('MPN','mpn'),('Manufacturer','manufacturer'),('LCSC','lcsc'),('Footprint','local_fp')]:
   for pr in children(symbol,'property'):
    if pr[1]==field:pr[2]=Q(c[key])
  if c.get('dnp'):
   if child(symbol,'dnp'):child(symbol,'dnp')[1]='yes'
   else:symbol.append(['dnp','yes'])
 for symbol in children(child(doc,'lib_symbols') or [],'symbol'):
  ref=str(symbol[1]).split('P_')[-1];c=by.get(ref)
  if c:
   for pr in children(symbol,'property'):
    if pr[1]=='Value':pr[2]=Q(c['value'])
    if pr[1]=='Footprint':pr[2]=Q(c['local_fp'])
 file.write_text(dump(doc))
file=R/'library/JMR.kicad_sym';doc=parse(file.read_text())
for symbol in children(doc,'symbol'):
 c=by.get(str(symbol[1]).removeprefix('P_'))
 if c:
  for pr in children(symbol,'property'):
   if pr[1]=='Value':pr[2]=Q(c['value'])
   if pr[1]=='Footprint':pr[2]=Q(c['local_fp'])
file.write_text(dump(doc))
print('Core supervisor correction applied to schematic/parts; synchronize PCB values after routing.')
