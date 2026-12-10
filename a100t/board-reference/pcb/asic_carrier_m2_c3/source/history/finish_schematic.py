"""Refresh C3 schematic and metadata without overwriting any routed PCB copper."""
from pathlib import Path
import copy,sys
R=Path(__file__).resolve().parents[1]
p=R/'source/revise_c3.py'
exec(compile(p.read_text().split('# Copper work begins')[0],str(p),'exec'))
# Explicit power-entry flags following the passive ferrites.
entry=parse((B/'01_power.kicad_sch').read_text())
libentry=next(x for x in children(child(entry,'lib_symbols'),'symbol') if x[1]=='JMR:SUPPLY_ENTRY')
base=next(x for x in children(entry,'symbol') if child(x,'lib_id')[1]=='JMR:SUPPLY_ENTRY')
page=R/'14_usb_programmer_1.kicad_sch';doc=parse(page.read_text());child(doc,'lib_symbols').append(copy.deepcopy(libentry))
for n,net in enumerate(['FTDI_PHY_3V3','FTDI_PLL_3V3']):
 x=round((200+n*40)/1.27)*1.27;y=200.66;s=copy.deepcopy(base);child(s,'at')[1:3]=[x,y];child(s,'uuid')[1]=g.uid('C3flag'+net)
 for prop_ in children(s,'property'):
  child(prop_,'at')[1:3]=[x,y]
  if prop_[1]=='Reference':prop_[2]=Q('#FLG'+str(20+n))
 instances=child(s,'instances');project=child(instances,'project');path=child(project,'path');path[1]=Q('/'+rootid+'/'+g.uid('14_usb_programmer_1'));child(path,'reference')[1]=Q('#FLG'+str(20+n));doc.append(s)
 doc.append(['global_label',Q(net),['shape','bidirectional'],['at',x,y,90],g.effects(.85),['uuid',g.uid('C3flaglabel'+net)],g.property_('Intersheetrefs','${INTERSHEET_REFS}',x,y,True)])
page.write_text(dump(doc))
# Arrange the index without overlapping sheet boxes.
root=parse((R/'jmr_carrier_c2.kicad_sch').read_text())
for i,s in enumerate(children(root,'sheet')):
 x=25+(i//8)*195;y=45+(i%8)*26
 child(s,'at')[1:3]=[x,y];child(s,'size')[1:3]=[170,16]
 for prop_ in children(s,'property'):child(prop_,'at')[1:3]=[x,y-2 if prop_[1]=='Sheetname' else y+18]
(R/'jmr_carrier_c2.kicad_sch').write_text(dump(root))
print('C3 schematic refreshed; PCB preserved')
