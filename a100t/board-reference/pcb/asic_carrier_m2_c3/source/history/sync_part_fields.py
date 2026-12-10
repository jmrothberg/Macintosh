"""Update purchasing fields without moving footprints or replacing routed copper."""
from pathlib import Path
import sys,json
r=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(r.parent/'asic_carrier_rev_c/source'))
from sexpr import parse,dump,children,child,prop,Q
cs={c['ref']:c for c in json.loads((r/'source/selected-parts.json').read_text())}
for path in r.glob('*.kicad_sch'):
 doc=parse(path.read_text())
 for sym in children(doc,'symbol'):
  field=prop(sym,'Reference');ref=field[2] if field else '';c=cs.get(ref)
  if not c:continue
  for key,val in [('MPN',c['mpn']),('Manufacturer',c['manufacturer']),('LCSC',c['lcsc'])]:
   ps=[p for p in children(sym,'property') if p[1]==key]
   if ps:ps[0][2]=Q(val)
   else:sym.append(['property',Q(key),Q(val),['at',0,0,0],['effects',['font',['size',1,1]],['hide','yes']]])
 path.write_text(dump(doc))
print('Schematic purchasing fields synchronized')
