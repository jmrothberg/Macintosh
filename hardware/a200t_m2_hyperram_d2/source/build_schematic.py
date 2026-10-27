"""Editable KiCad hierarchical schematic from explicit physical pin model.
Pin functions come from AMD's current installed package database and datasheets.
This does not replace the independent circuit/footprint release audit.
"""
from pathlib import Path
import json,csv,uuid,copy,math
import pcbnew as p
from sexpr import Q,dump
R=Path(__file__).resolve().parents[1];N='jmr_a200t_hyperram_d2'
parts=json.loads((R/'source/components.json').read_text());by={c['ref']:c for c in parts}
NS=uuid.UUID('d282b388-f54c-4c9d-b57f-8613ef262115')
uid=lambda n:str(uuid.uuid5(NS,n))
def effects(size=.85):return ['effects',['font',['size',size,size]]]
def prop(k,z,x=0,y=0,hide=False):return ['property',Q(k),Q(z),['at',x,y,0],effects()+([['hide','yes']] if hide else [])]
def base(id,title):return ['kicad_sch',['version',20250114],['generator','eeschema'],['uuid',id],['paper',Q('A3')],['title_block',['title',Q(title)],['date',Q('2026-10-27')],['rev',Q('D1')],['company',Q('JMR Enterprise')]],['lib_symbols']]
for ref in ['U2','U4','U7']:
 c=by[ref]
 if ref=='U2' and c['mpn']=='TPS54618RTER':
  c['names']={'1':'VIN','2':'VIN','3':'GND','4':'GND','5':'AGND','6':'VSENSE','7':'COMP','8':'RT / CLK','9':'SS / TR','10':'PH','11':'PH','12':'PH','13':'BOOT','14':'PWRGD','15':'EN (internal pullup)','16':'VIN','17':'EP / GND'}
  # PH10/11/12 are one internally common power output, not three drivers.
  c['types']={str(i):'power_in' if i in [1,2,3,4,5,16,17] else 'power_out' if i==10 else 'open_collector' if i==14 else 'output' if i==7 else 'passive' if i in [8,9,11,12] else 'input' for i in range(1,18)}
 elif ref=='U2':c['names']={'1':'EN','2':'GND','3':'SW','4':'VIN','5':'FB'};c['types']={'1':'input','2':'power_in','3':'power_out','4':'power_in','5':'input'}
 else:c['names']={'1':'IN','2':'GND','3':'EN','4':'NC','5':'OUT'};c['types']={'1':'power_in','2':'power_in','3':'input','4':'passive','5':'power_out'}
by['U5']['names']={'1':'CS#','2':'DO / IO1','3':'WP# / IO2','4':'GND','5':'DI / IO0','6':'CLK','7':'HOLD# / IO3','8':'VCC'}
by['U5']['types']={'1':'input','2':'tri_state','3':'input','4':'power_in','5':'input','6':'input','7':'input','8':'power_in'}
by['J2']['types']={'1':'power_out','2':'power_out'}
for pin,n in by['J1']['pins'].items():
 if n in ['SYS_CLK','RESET_N','UART_RX','SD_MISO','DIV_SEL0','DIV_SEL1'] or (n or '').startswith('GPIO_IN'):by['J1']['types'][pin]='output'
for pin,n in by['U6']['pins'].items():
 by['U6']['types'][pin]='power_in' if n in ['HR_1V8','GND'] else 'bidirectional' if n and (n.startswith('HR_DQ') or n=='HR_RWDS') else 'input' if n else 'passive'
 by['U6']['names'][pin]=n or 'RFU'
pp={a['ball']:a for a in csv.DictReader((R/'evidence/vivado-package-pins.csv').open())}
groups={}
for pin,n in by['U1']['pins'].items():
 a=pp[pin];fn=a['pin_function']
 group='Bank '+a['bank'] if fn.startswith(('IO_','VCCO')) else 'Power and ground' if n in ['GND','FPGA_1V0','FPGA_1V8','ADC_1V8'] else 'Configuration and unused transceivers'
 groups.setdefault(group,[]).append(pin)
units=[]
for group,pins in groups.items():
 for i in range(0,len(pins),50):units.append((group+(' '+str(i//50+1) if len(pins)>50 else ''),pins[i:i+50]))
symbols={};endpoints={}
for c in parts:
 ref=c['ref'];name='P_'+ref;uu=units if ref=='U1' else [(c['value'],list(c['pins']))]
 s=['symbol',Q('Card:'+name),['pin_names',['offset',.508]],['exclude_from_sim','no'],['in_bom','yes'],['on_board','yes'],prop('Reference',ref,0,5),prop('Value',c['value'],0,3),prop('Footprint',c['footprint'],hide=True)]
 for unit,(title,pins) in enumerate(uu,1):
  half=(len(pins)+1)//2;h=max(5.08,math.ceil(half/2)*2.54);w=38.1 if ref=='U1' else 17.78
  su=['symbol',Q(name+'_'+str(unit)+'_1'),['rectangle',['start',-w,h],['end',w,-h],['stroke',['width',.254],['type','default']],['fill',['type','background']]]]
  ep={}
  for j,pin in enumerate(pins):
   side=j//half;k=j%half;x=(-1 if side==0 else 1)*(w+2.54);y=(math.ceil(half/2)-1)*2.54-k*2.54;ang=0 if side==0 else 180
   typ=c['types'].get(pin,'passive');fn=c['names'].get(pin,c['pins'][pin] or 'NC')
   su.append(['pin',typ,'line',['at',x,y,ang],['length',2.54],['name',Q(fn),effects(.7)],['number',Q(pin),effects(.7)]])
   ep[pin]=(x,y,ang)
  s.append(su);endpoints[(ref,unit)]=(ep,h,title)
 symbols[ref]=s
rootid=uid('root');root=base(rootid,'A200T + 64 MiB HyperRAM / D4-derived card')
pages=[('FPGA '+title,[('U1',i)]) for i,(title,pins) in enumerate(units,1)]
for sec in ['connector','power','configuration','hyperram','decoupling']:
 refs=[c['ref'] for c in parts if c['ref']!='U1' and c['section']==sec]
 for i in range(0,len(refs),8):pages.append((sec+' '+str(i//8+1),[(ref,1) for ref in refs[i:i+8]]))
paths={}
for page,(title,entries) in enumerate(pages,2):
 sid=uid('sheet'+title);fn='sheet_'+str(page).zfill(2)+'.kicad_sch';doc=base(uid('doc'+title),title);cache=doc[-1];seen=set()
 sx=25.4+(page-2)//12*90;sy=25.4+(page-2)%12*17.78
 root.append(['sheet',['at',sx,sy],['size',80,12.7],['stroke',['width',.1524],['type','default']],['fill',['color',0,0,0,0]],['uuid',sid],prop('Sheetname',title,sx,sy-1),prop('Sheetfile',fn,sx,sy+13.7),['instances',['project',Q(N),['path',Q('/'+rootid),['page',Q(str(page))]]]]])
 for i,(ref,unit) in enumerate(entries):
  c=by[ref];ep,h,label=endpoints[(ref,unit)];x=139.7 if len(entries)==1 else 88.9+(i//4)*180.34;y=106.68 if len(entries)==1 else 35.56+(i%4)*55.88
  if ref not in seen:cache.append(copy.deepcopy(symbols[ref]));seen.add(ref)
  iid=uid('instance'+ref+str(unit));paths.setdefault(ref,(sid,iid))
  doc.append(['symbol',['lib_id',Q('Card:P_'+ref)],['at',x,y,0],['unit',unit],['exclude_from_sim','no'],['in_bom','yes'],['on_board','yes'],['dnp','no'],['uuid',iid],prop('Reference',ref,x,y-h-6),prop('Value',c['value'],x,y-h-3),prop('Footprint',c['footprint'],x,y,True),prop('MPN',c['mpn'],x,y,True),['instances',['project',Q(N),['path',Q('/'+rootid+'/'+sid),['reference',Q(ref)],['unit',unit]]]]])
  for pin,(px,py,ang) in ep.items():
   gx=round(x+px,4);gy=round(y-py,4);n=c['pins'][pin];ident=ref+str(unit)+pin
   if not n:doc.append(['no_connect',['at',gx,gy],['uuid',uid('nc'+ident)]]);continue
   ex=round(gx+(-2.54 if ang==0 else 2.54),4)
   doc.append(['wire',['pts',['xy',gx,gy],['xy',ex,gy]],['stroke',['width',0],['type','default']],['uuid',uid('wire'+ident)]])
   doc.append(['global_label',Q(n),['shape','bidirectional'],['at',ex,gy,ang],effects(.8)+[['justify','right' if ang==0 else 'left']],['uuid',uid('net'+ident)],prop('Intersheetrefs','${INTERSHEET_REFS}',ex,gy,True)])
 (R/fn).write_text(dump(doc)+'\n')
# Flags identify actual passive-filter power outputs; they do not certify supply capacity.
flag=['symbol',Q('Card:Supply'),['power'],['pin_names',['offset',0]],['in_bom','no'],['on_board','no'],prop('Reference','#FLG',hide=True),prop('Value','PWR_FLAG',hide=True),['symbol',Q('Supply_1_1'),['pin','power_out','line',['at',0,0,90],['length',0],['name',Q('PWR_FLAG'),effects()],['number',Q('1'),effects()]]]]
root[-1] if False else None
root[6] if False else None
next(x for x in root if isinstance(x,list) and x[0]=='lib_symbols').append(flag)
for i,n in enumerate(['FPGA_1V0','ADC_1V8']):
 x=330.2;y=50.8+i*25.4;ref='#FLG'+str(i+1)
 root.append(['symbol',['lib_id',Q('Card:Supply')],['at',x,y,0],['unit',1],['in_bom','no'],['on_board','no'],['uuid',uid(ref)],prop('Reference',ref,x,y,True),prop('Value','PWR_FLAG',x,y,True),['instances',['project',Q(N),['path',Q('/'+rootid),['reference',Q(ref)],['unit',1]]]]])
 root.append(['global_label',Q(n),['shape','bidirectional'],['at',x,y,0],effects(),['uuid',uid('flag'+n)],prop('Intersheetrefs','${INTERSHEET_REFS}',x,y,True)])
root.append(['text',Q('A100T D4-derived card only. Motherboard unchanged.\n3.3 V via J2; M.2 power fingers remain disconnected.\nD4 VIN/FB correction checked; new TPS54618 core power stage.\n64 MiB HyperRAM on dedicated 1.8 V bank 13.\nTape-mounted FPGA card; ASIC post is not a mounting datum.\nManufacturing status and hardware-test limits: see release_status.json.'),['at',300,150,0],effects(1.2)+[['justify','left','top']],['uuid',uid('overview')]])
root.append(['sheet_instances',['path',Q('/'),['page',Q('1')]]])
(R/(N+'.kicad_sch')).write_text(dump(root)+'\n')
lib=['kicad_symbol_lib',['version',20241209],['generator','kicad_symbol_editor']]
for ref,s in symbols.items():
 s=copy.deepcopy(s);s[1]=Q('P_'+ref);lib.append(s)
s=copy.deepcopy(flag);s[1]=Q('Supply');lib.append(s)
(R/'library/Card.kicad_sym').write_text(dump(lib)+'\n')
(R/'sym-lib-table').write_text('(sym_lib_table (version 7) (lib (name "Card") (type "KiCad") (uri "${KIPRJMOD}/library/Card.kicad_sym") (options "") (descr "Physical-pin symbols")))\n')
b=p.LoadBoard(str(R/(N+'.kicad_pcb')))
for f in b.GetFootprints():
 if f.GetReference() not in paths:continue
 path=p.KIID_PATH()
 for item in [rootid,*paths[f.GetReference()]]:path.push_back(p.KIID(item))
 f.SetPath(path)
 f.SetField('MPN',by[f.GetReference()]['mpn']);f.GetField('MPN').SetVisible(False)
p.SaveBoard(str(R/(N+'.kicad_pcb')),b)
print('Wrote',len(pages)+1,'editable schematic sheets')
