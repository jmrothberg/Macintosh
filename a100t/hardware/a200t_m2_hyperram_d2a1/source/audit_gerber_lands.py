"""Independently parse final Gerbers and compare all Cu/mask/paste pad apertures.

Run with the isolated Gerbonara 1.6.3 dependency and Python 3.12. Does not use
KiCad's plot reader or infer final output correctness from a library name.
"""
from pathlib import Path
import json,sys,math,hashlib
from gerbonara import GerberFile
from gerbonara.graphic_objects import Flash
from gerbonara.utils import MM
R=Path(__file__).resolve().parents[1];folder=Path(sys.argv[1])
audit=json.loads((R/'review/footprint-audit.json').read_text())
ext={'F.Cu':'gtl','B.Cu':'gbl','F.Mask':'gts','B.Mask':'gbs','F.Paste':'gtp','B.Paste':'gbp'}
files={l:next(folder.glob('*.'+e)) for l,e in ext.items()}
objects={l:[o for o in GerberFile.open(path).objects if isinstance(o,Flash)] for l,path in files.items()}
transform=json.loads((folder/'plot-transform.json').read_text()) if (folder/'plot-transform.json').exists() else dict(card_translation_mm=[0,0],aux_origin_mm=[0,0]);tx,ty=transform['card_translation_mm'];ax,ay=transform['aux_origin_mm']
errors=[];checked=[]
for rec in audit['records']:
 ref=rec['reference'];rot=math.radians(rec['rotation_degrees'])
 for pin,pad in rec['embedded_pads'].items():
  for layer in ext:
   if layer not in pad['layers']:continue
   sx,sy=rec['independent_land_reconstruction'][pin][2:]
   if 'Mask' in layer:sx+=2*pad['mask_expansion_mm'];sy+=2*pad['mask_expansion_mm']
   elif 'Paste' in layer:sx+=2*pad['paste_margin_mm'][0];sy+=2*pad['paste_margin_mm'][1]
   expected=[abs(math.cos(rot))*sx+abs(math.sin(rot))*sy,abs(math.sin(rot))*sx+abs(math.cos(rot))*sy]
   # Rotation of rectangular copper and apertures is exported in the macro.
   x,y=pad['global_center_mm'];x=x+tx-ax;y=ay-y-ty;near=[]
   for o in objects[layer]:
    component=o.attrs.get('.P',o.attrs.get('.C',('',)))[0]
    if component!=ref:continue
    if abs(o.x-x)<.000003 and abs(o.y-y)<.000003:near.append(o)
   if len(near)!=1:errors.append(dict(reference=ref,pin=pin,layer=layer,error='Expected exactly one aperture',found=len(near)));continue
   o=near[0];(x0,y0),(x1,y1)=o.bounding_box(unit=MM);actual=[x1-x0,y1-y0]
   tolerance=.0026 if ref=='J1' else .000006
   if max(abs(a-z) for a,z in zip(actual,expected))>tolerance or not o.polarity_dark:
    errors.append(dict(reference=ref,pin=pin,layer=layer,error='Aperture dimension/polarity mismatch',expected_mm=expected,actual_mm=actual))
   if layer.endswith('Cu') and o.attrs.get('.P')!=(ref,pin):
    errors.append(dict(reference=ref,pin=pin,layer=layer,error='Pin numbering differs in copper Gerber',attribute=o.attrs.get('.P')))
   checked.append(dict(reference=ref,pin=pin,layer=layer,plot_center_mm=[o.x,o.y],aperture_mm=actual))
for layer in ['F.Paste','B.Paste']:
 for o in objects[layer]:
  ref=o.attrs.get('.C',('',))[0]
  if ref in ['J1','J2','J3','TP1','TP2']:errors.append(dict(reference=ref,layer=layer,error='Unexpected paste on non-SMT item'))
result=dict(parser='Gerbonara 1.6.3, independent of KiCad',scope='Every assembled footprint and bare contact/test pad, copper/mask/paste apertures; all pin numbers in copper',files={l:dict(path=str(p.resolve()),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for l,p in files.items()},apertures_checked=len(checked),checks=checked,errors=errors,pass_all=not errors)
(folder.parent/'land-aperture-audit.json').write_text(json.dumps(result,indent=2)+'\n')
print('Independent Gerber pad checks:',len(checked),'errors:',len(errors))
for e in errors[:30]:print(e)
raise SystemExit(bool(errors))
