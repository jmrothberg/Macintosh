"""C3 precision core LDO, minimum load, reverse-current bypass. One-time edit."""
from pathlib import Path
import sys,json,copy,shutil
import pcbnew as p
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R.parent/'asic_carrier_rev_c/source'))
from sexpr import parse,dump,child,children,prop,Q
import build as g
cs=json.loads((R/'source/selected-parts.json').read_text());by={c['ref']:c for c in cs};assert 'D12' not in by
by['U2'].update(value='TLV76118DCYR',mpn='TLV76118DCYR',lcsc='',sourcing='JLC_GLOBAL_SOURCING_REQUIRED',note='TI SBVS349D: 1.8V +/-1.75% over temperature and 1mA-1A load for VIN>=3V. R9 ensures minimum load. D12 bypasses reverse current. Confirm JLC global sourcing; DigiKey 296-TLV76118DCYRCT-ND.')
by['R9'].update(value='1.5k',mpn='0603WAF1501T5E',lcsc='C22843',manufacturer='UNI-ROYAL',dnp=False,note='1.5k minimum-load bleeder via R8=0: >1mA at minimum core voltage. This is not a supervisor divider.')
c=copy.deepcopy(by['D1']);c.update(ref='D12',value='PMEG2010ER',mpn='PMEG2010ER,115',manufacturer='Nexperia',lcsc='C82288',footprint='Diode_SMD:Nexperia_CFP3_SOD-123W',local_fp='JMR:Nexperia_CFP3_SOD-123W',pins={'1':'VDD_IO','2':'VCORE_REG'},names={'1':'K','2':'A'},types={'1':'passive','2':'passive'},xy=[70,47.5],angle=0,section='01_power',dnp=False,note='Reverse-current bypass: cathode to LDO input VDD_IO, anode to output VCORE_REG. TI TLV761 datasheet Fig 7-1. Dedicated Nexperia CFP3 SOD123W footprint; 3D body uses equivalent SOD123F approximation.')
cs.append(c);by[c['ref']]=c
for name in ['components.json','selected-parts.json']:(R/'source'/name).write_text(json.dumps(cs,indent=2)+'\n')
for file in R.glob('*.kicad_sch'):
 doc=parse(file.read_text());change=False
 for sym in children(doc,'symbol'):
  pr=prop(sym,'Reference');ref=pr[2] if pr else None
  if ref not in ['U2','R9']:continue
  change=True
  for field,key in [('Value','value'),('MPN','mpn'),('Manufacturer','manufacturer'),('LCSC','lcsc')]:
   pr=prop(sym,field)
   if pr:pr[2]=Q(by[ref][key])
  if child(sym,'dnp'):child(sym,'dnp')[1]='no'
 for sym in children(child(doc,'lib_symbols') or [],'symbol'):
  ref=str(sym[1]).removeprefix('JMR:P_')
  if ref in ['U2','R9']:prop(sym,'Value')[2]=Q(by[ref]['value']);change=True
 if change:file.write_text(dump(doc))
libfile=R/'library/JMR.kicad_sym';lib=parse(libfile.read_text())
for sym in children(lib,'symbol'):
 ref=str(sym[1]).removeprefix('P_')
 if ref in ['U2','R9']:prop(sym,'Value')[2]=Q(by[ref]['value'])
sym,ends,w,h=g.make_symbol(c);lib.append(copy.deepcopy(sym));libfile.write_text(dump(lib))
root=parse((R/'jmr_carrier_c3.kicad_sch').read_text());rootid=child(root,'uuid')[1]
sheet=next(s for s in children(root,'sheet') if prop(s,'Sheetfile')[2]=='01_power.kicad_sch');sid=child(sheet,'uuid')[1]
page=R/'01_power.kicad_sch';doc=parse(page.read_text());sym[1]=Q('JMR:'+sym[1]);child(doc,'lib_symbols').append(sym)
x,y=256.54,100.33
inst=['symbol',['lib_id',Q('JMR:P_D12')],['at',x,y,0],['unit',1],['exclude_from_sim','no'],['in_bom','yes'],['on_board','yes'],['dnp','no'],['uuid',g.uid('D12')],g.property_('Reference','D12',x,y-7.62),g.property_('Value',c['value'],x,y-5.08),g.property_('Footprint',c['local_fp'],x,y,True),g.property_('MPN',c['mpn'],x,y,True),g.property_('Manufacturer',c['manufacturer'],x,y,True),g.property_('LCSC',c['lcsc'],x,y,True),['instances',['project',Q('jmr_carrier_c3'),['path',Q('/'+rootid+'/'+sid),['reference',Q('D12')],['unit',1]]]]]
doc.append(inst)
for pin,(px,py,a) in ends.items():
 gx=round(x+px,3);gy=round(y-py,3);ox=round(gx+(-2.54 if px<0 else 2.54),3)
 doc.append(['wire',['pts',['xy',gx,gy],['xy',ox,gy]],['stroke',['width',0],['type','default']],['uuid',g.uid('D12'+pin+'wire')]])
 doc.append(['global_label',Q(c['pins'][pin]),['shape','bidirectional'],['at',ox,gy,0 if px<0 else 180],['effects',['font',['size',.85,.85]],['justify','right' if px<0 else 'left']],['uuid',g.uid('D12'+pin+'net')],g.property_('Intersheetrefs','${INTERSHEET_REFS}',ox,gy,True)])
doc.append(['text',Q('D12: reverse-current bypass for U2.\nR9 on reset sheet supplies the 1 mA minimum load.'),['at',227.33,114.30,0],['effects',['font',['size',1,1]],['justify','left']],['uuid',g.uid('D12_explanation')]])
page.write_text(dump(doc))
fpname=c['footprint'].split(':')[1];fpfile=R/'library/JMR.pretty'/(fpname+'.kicad_mod')
s=Path('/usr/share/kicad/footprints/Diode_SMD.pretty',fpname+'.kicad_mod').read_text();s=s.replace('${KICAD9_3DMODEL_DIR}/Diode_SMD.3dshapes/Nexperia_CFP3_SOD-123W.step','${KIPRJMOD}/library/3dmodels/Diode_SMD.3dshapes/D_SOD-123F.step');fpfile.write_text(s)
board=R/'jmr_carrier_c3.kicad_pcb';shutil.copy2(board,'/tmp/jmr-c3-before-power-correction.kicad_pcb');b=p.LoadBoard(str(board));fs={f.GetReference():f for f in b.GetFootprints()}
for ref in ['U2','R9']:
 f=fs[ref];f.SetValue(by[ref]['value']);f.SetAttributes(f.GetAttributes() & ~p.FP_DNP)
 for field,key in [('MPN','mpn'),('Manufacturer','manufacturer'),('LCSC','lcsc')]:
  pr=f.GetFieldByName(field)
  if pr:pr.SetText(by[ref][key])
f=p.FootprintLoad(str(fpfile.parent),fpname);f.SetReference('D12');f.SetValue(c['value']);f.SetFPID(p.LIB_ID('JMR',fpname));f.SetPosition(p.VECTOR2I(p.FromMM(70),p.FromMM(44)));f.Value().SetVisible(False);f.Reference().SetLayer(p.F_Fab)
path=p.KIID_PATH()
for u in [rootid,sid,g.uid('D12')]:path.push_back(p.KIID(u))
f.SetPath(path)
for q in f.Pads():q.SetNet(b.FindNet(c['pins'][q.GetNumber()]))
b.Add(f);p.SaveBoard(str(board),b)
print('U2 upgraded; R9 fitted minimum load; D12 added. Route D12 before re-export/order.')
for q in f.Pads():print(q.GetNumber(),q.GetNetname(),p.ToMM(q.GetPosition().x),p.ToMM(q.GetPosition().y))
