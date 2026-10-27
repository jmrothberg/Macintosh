"""Create C3 candidate from immutable C2: USB JTAG+UART, destination-powered isolation.
Never generates release files. Run only when rebuilding the C3 working candidate.
"""
from pathlib import Path
import copy,json,sys,shutil,math
import pcbnew as p
R=Path(__file__).resolve().parents[1]; B=R.parent/'asic_carrier_m2_c2'
sys.path.insert(0,str(R.parent/'asic_carrier_rev_c/source'))
from sexpr import parse,dump,child,children,prop,Q
import build as g
cs=json.loads((B/'source/selected-parts.json').read_text()); by={c['ref']:c for c in cs}; new=[]
def clone(ref,template,pins,xy,value=None):
 c=copy.deepcopy(by[template]);c.update(ref=ref,pins={str(k):v for k,v in pins.items()},xy=list(xy),section='14_usb_programmer')
 if value:c['value']=value
 c['note']='C3 onboard programmer; see docs/C3_ENGINEERING.md';new.append(c);return c
# FTDI manufacturer DS_FT2232H v2.9 sections 3.1.3 and 6.1.
sym=next(s for s in children(parse(Path('/usr/share/kicad/symbols/Interface_USB.kicad_sym').read_text()),'symbol') if s[1]=='FT2232HL')
names={};types={}
for unit in children(sym,'symbol'):
 for pin in children(unit,'pin'): n=child(pin,'number')[1];names[n]=child(pin,'name')[1];types[n]=pin[1]
pins={str(i):None for i in range(1,65)}
for i in [1,5,10,11,13,15,25,35,47,51]:pins[str(i)]='GND'
for i in [20,31,42,50,56]:pins[str(i)]='CONSOLE_3V3'
for i in [12,37,49,64]:pins[str(i)]='FTDI_1V8'
pins.update({'2':'FTDI_XI','3':'FTDI_XO','4':'FTDI_PHY_3V3','9':'FTDI_PLL_3V3','6':'FTDI_REF','7':'USB_CON_DM','8':'USB_CON_DP','14':'FTDI_RESET_N','16':'PROG_TCK_RAW','17':'PROG_TDI_RAW','18':'PROG_TDO_IN','19':'PROG_TMS_RAW','21':'PROG_TDO_OE_N','38':'CONSOLE_TX_RAW','39':'CONSOLE_RX'})
by['U4'].update(value='FT2232HL',mpn='FT2232HL-REEL',manufacturer='FTDI',lcsc='C27882',footprint='Package_QFP:LQFP-64_10x10mm_P0.5mm',local_fp='JMR:LQFP-64_10x10mm_P0.5mm',pins=pins,names=names,types=types,section='14_usb_programmer',xy=[144,39],angle=0,note='A: MPSSE JTAG; B: UART console. No EEPROM; default VID/PID 0403:6010. Separate 1.8V domain, never ASIC core.')
new.append(by['U4'])
# Return buffers are powered by the receiving domain; no direct cross-domain drive.
for ref,raw,net,xy in [('U28','PROG_TCK_RAW','PROG_TCK_DRV',(53,84)),('U29','PROG_TDI_RAW','PROG_TDI_DRV',(53,90)),('U30','PROG_TMS_RAW','PROG_TMS_DRV',(53,96)),('U31','KB_TDO','PROG_TDO_DRV',(123,54))]:
 c=clone(ref,'U13',{1:'PROG_TDO_OE_N' if ref=='U31' else 'GND',2:raw,3:'GND',4:net,5:'CONSOLE_3V3' if ref=='U31' else 'VDD_IO'},xy)
for ref,a,b,xy in [('R100','PROG_TCK_DRV','KB_TCK',(57,84)),('R101','PROG_TDI_DRV','KB_TDI',(57,90)),('R102','PROG_TMS_DRV','KB_TMS',(57,96)),('R103','PROG_TDO_DRV','PROG_TDO_IN',(123,58))]:
 c=clone(ref,'R32',{1:a,2:b},xy)
 if ref=='R103':
  c.update(value='1k',mpn=by['R56']['mpn'],lcsc=by['R56']['lcsc'],manufacturer=by['R56']['manufacturer'])
# FTDI reset pull-up, current-reference resistor and deterministic idle source levels.
clone('R104','R10',{1:'CONSOLE_3V3',2:'FTDI_RESET_N'},(132,27))
r=clone('R105','R10',{1:'FTDI_REF',2:'GND'},(135,40),'12k');r.update(mpn='RC0603FR-0712KL',manufacturer='YAGEO',lcsc='C114659')
for ref,a,b,xy in [('R106','PROG_TCK_RAW','GND',(47,84)),('R107','PROG_TDI_RAW','CONSOLE_3V3',(47,90)),('R108','PROG_TMS_RAW','CONSOLE_3V3',(47,96))]:clone(ref,'R10',{1:a,2:b},xy)
clone('R109','R10',{1:'CONSOLE_3V3',2:'PROG_TDO_OE_N'},(119,58))
# 12MHz crystal +/-10ppm initial and +/-10ppm temperature, 10pF load.
y=clone('Y2','Y1',{1:'FTDI_XI',2:'GND',3:'FTDI_XO',4:'GND'},(132.5,35.5),'12MHz crystal 10pF')
y.update(mpn='C3E-12.000-10-1010-R',manufacturer='AKER',lcsc='C6477427',footprint='Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm',local_fp='JMR:Crystal_SMD_3225-4Pin_3.2x2.5mm',names={'1':'XI','2':'CASE','3':'XO','4':'CASE'},types={'1':'passive','2':'passive','3':'passive','4':'passive'})
for ref,net,xy in [('C100','FTDI_XI',(132,32)),('C101','FTDI_XO',(131.5,39))]:
 c=clone(ref,'C28',{1:net,2:'GND'},xy,'12p');c.update(mpn='GRM1885C1H120JA01D',manufacturer='Murata',lcsc='C71665')
# Separate PHY/PLL ferrite feeds and local bypassing.
for ref,net,xy in [('FB1','FTDI_PHY_3V3',(138,27)),('FB2','FTDI_PLL_3V3',(141.5,27))]:
 c=clone(ref,'R3',{1:'CONSOLE_3V3',2:net},xy,'600R @100MHz ferrite');c.update(mpn='BLM18AG601SN1D',manufacturer='Murata',lcsc='C19330',kind='inductor')
for ref,net,xy in [('C102','FTDI_PHY_3V3',(135.5,31)),('C103','FTDI_PLL_3V3',(139,30)),('C104','FTDI_1V8',(135,43)),('C105','FTDI_1V8',(153,40)),('C106','FTDI_1V8',(143,30)),('C107','CONSOLE_3V3',(146.5,47)),('C108','CONSOLE_3V3',(153,46)),('C109','CONSOLE_3V3',(153,43)),('C110','CONSOLE_3V3',(153,31)),('C111','VDD_IO',(53,81)),('C112','VDD_IO',(53,87)),('C113','VDD_IO',(53,93)),('C114','CONSOLE_3V3',(119,54))]:clone(ref,'C28',{1:net,2:'GND'},xy)
clone('C115','C7',{1:'FTDI_1V8',2:'GND'},(153,36.5))
clone('C116','C7',{1:'CONSOLE_3V3',2:'GND'},(136,56))
# The existing M.2 socket, power rails, reset and ASIC signal contract are untouched.
# Reuse existing console power and destination-powered UART buffers.
moves={'U12':(132,54,0),'C26':(128,54,90),'C27':(132,58,0),'C28':(136,53,0)}
cs=[c for c in cs if c['ref']!='U4']+new
for c in cs:
 c['local_fp']='JMR:'+c['footprint'].split(':')[1]
 if c['ref'] in moves:c['xy']=list(moves[c['ref']][:2]);c['angle']=moves[c['ref']][2]
for file in ['components.json','selected-parts.json']:(R/'source'/file).write_text(json.dumps(cs,indent=2)+'\n')
# Remove U4 symbol and its old wire/label nodes from original console sheet.
root=parse((B/'jmr_carrier_c2.kicad_sch').read_text());rootid=child(root,'uuid')[1]
old=parse((B/'04_console.kicad_sch').read_text());ids={g.uid('U4')}
for i in range(1,17):
 for suffix in ['nc','wire','net']:ids.add(g.uid('U4'+str(i)+suffix))
old[:]=[n for n in old if not (isinstance(n,list) and child(n,'uuid') and child(n,'uuid')[1] in ids)]
(R/'04_console.kicad_sch').write_text(dump(old))
# Regenerate only the programmer pages; original sheets keep their circuit identity.
lib=parse((B/'library/JMR.kicad_sym').read_text());lib[:]=[n for n in lib if not (isinstance(n,list) and n[0]=='symbol' and n[1]=='P_U4')]
for c in new:
 s,*_=g.make_symbol(c);lib.append(s)
(R/'library/JMR.kicad_sym').write_text(dump(lib))
# Paginate components with ample room: the 64-pin FTDI receives its own page.
groups=[[by['U4']], [c for c in new if c['ref']!='U4']]
paths={}
for gi,group in enumerate(groups):
 sec=f'14_usb_programmer_{gi+1}';sid=g.uid(sec)
 root.append(['sheet',['at',245,245+gi*20],['size',120,16],['fields_autoplaced','yes'],['stroke',['width',.1524],['type','default']],['fill',['color',0,0,0,0]],['uuid',sid],g.property_('Sheetname',sec.upper(),245,243+gi*20),g.property_('Sheetfile',sec+'.kicad_sch',245,262+gi*20),['instances',['project',Q('jmr_carrier_c2'),['path',Q('/'+rootid),['page',Q(str(14+gi))]]]]])
 doc=['kicad_sch',['version','20250114'],['generator','eeschema'],['uuid',g.uid('doc'+sec)],['paper',Q('A2')],['title_block',['title',Q('C3 USB PROGRAMMING AND CONSOLE')],['date',Q('2026-09-09')],['rev',Q('C3 WORKING')]],['lib_symbols']]; ls=child(doc,'lib_symbols');col=0;ypos=30
 for c in group:
  sym,ends,w,h=g.make_symbol(c);sym=copy.deepcopy(sym);sym[1]=Q('JMR:'+sym[1]);ls.append(sym);height=max(22,2*h+18)
  if ypos+height>375:col+=1;ypos=30
  x=round((60+col*100)/1.27)*1.27;cy=round((ypos+h+7)/1.27)*1.27
  doc.append(['symbol',['lib_id',Q('JMR:P_'+c['ref'])],['at',x,cy,0],['unit',1],['exclude_from_sim','no'],['in_bom','yes'],['on_board','yes'],['dnp','no'],['uuid',g.uid(c['ref'])],g.property_('Reference',c['ref'],x,cy-h-5),g.property_('Value',c['value'],x,cy-h-2.5),g.property_('Footprint',c['local_fp'],x,cy,True),g.property_('MPN',c['mpn'],x,cy,True),g.property_('Manufacturer',c['manufacturer'],x,cy,True),g.property_('LCSC',c['lcsc'],x,cy,True),['instances',['project',Q('jmr_carrier_c2'),['path',Q('/'+rootid+'/'+sid),['reference',Q(c['ref'])],['unit',1]]]]])
  paths[c['ref']]=(sid,g.uid(c['ref']))
  for pin,(px,py,ang) in ends.items():
   gx=round(x+px,3);gy=round(cy-py,3);net=c['pins'][pin]
   if net is None:doc.append(['no_connect',['at',gx,gy],['uuid',g.uid(c['ref']+pin+'nc')]])
   else:
    ox=round(gx+(-2.54 if px<0 else 2.54),3);doc.append(['wire',['pts',['xy',gx,gy],['xy',ox,gy]],['stroke',['width',0],['type','default']],['uuid',g.uid(c['ref']+pin+'wire')]])
    doc.append(['global_label',Q(net),['shape','bidirectional'],['at',ox,gy,0 if px<0 else 180],['effects',['font',['size',.85,.85]],['justify','right' if px<0 else 'left']],['uuid',g.uid(c['ref']+pin+'net')],g.property_('Intersheetrefs','${INTERSHEET_REFS}',ox,gy,True)])
  ypos+=height
 (R/(sec+'.kicad_sch')).write_text(dump(doc))
(R/'jmr_carrier_c2.kicad_sch').write_text(dump(root))
# Copper work begins from C2. Remove only copper incident to moved/removed pads,
# plus top-layer copper intersecting newly occupied lands. Review all removals.
b=p.LoadBoard(str(B/'jmr_carrier_c2.kicad_pcb'));fs={f.GetReference():f for f in b.GetFootprints()};mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
removed=[]; detached=[]
logo=fs['LOGO1'];center=logo.GetPosition()
for item in logo.GraphicalItems():
 if isinstance(item,p.PCB_SHAPE):
  for get,set_ in [('GetStart','SetStart'),('GetEnd','SetEnd')]:
   q=getattr(item,get)();getattr(item,set_)(p.VECTOR2I(center.x+round((q.x-center.x)*.5),center.y+round((q.y-center.y)*.5)))
logo.SetPosition(v(28,61.5))
p.FootprintSave(str(R/'library/JMR.pretty'),logo)
for d in b.GetDrawings():
 if not isinstance(d,p.PCB_TEXT):continue
 text=d.GetText()
 mapping={'8.333 DEFAULT':'25 DEFAULT','6.25':'12.5','3.125':'6.25','12.5 OC':'3.125','USB CONSOLE':'USB CONSOLE + PROGRAM'}
 if text in mapping:d.SetText(mapping[text])
 if text in ['BOX = SHUNT BOTH PINS','POWER OFF TO CHANGE']:
  d.SetPosition(v(38,91.5 if text.startswith('BOX') else 93));d.SetText('SHUNT = 1' if text.startswith('BOX') else 'CHANGE WHEN OFF');d.SetTextSize(v(.85,.85))
 if text=='USB CONSOLE':d.SetPosition(v(161,27));d.SetText('CONSOLE\n+ PROGRAM');d.SetTextSize(v(.85,.85))
for ref in ['U4',*moves]:
 f=fs[ref]
 for t in list(b.GetTracks()):
  if any(t.GetNetCode()==pad.GetNetCode() and (pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd())) for pad in f.Pads()):removed.append(str(t.m_Uuid.AsString()));detached.append(t);b.Remove(t)
 if ref=='U4':detached.append(f);b.Remove(f)
 else:x,y,a=moves[ref];f.SetPosition(v(x,y));f.SetOrientationDegrees(a)
for name in sorted({n for c in new for n in c['pins'].values() if n}):
 if name not in b.GetNetsByName():b.Add(p.NETINFO_ITEM(b,name))
libdir=R/'library/JMR.pretty'
for c in new:
 libname,fp=c['footprint'].split(':')
 if not (libdir/(fp+'.kicad_mod')).exists():shutil.copy2(Path('/usr/share/kicad/footprints')/(libname+'.pretty')/(fp+'.kicad_mod'),libdir/(fp+'.kicad_mod'))
 f=p.FootprintLoad(str(libdir),fp);f.SetReference(c['ref']);f.SetValue(c['value']);f.SetFPID(p.LIB_ID('JMR',fp));f.SetPosition(v(*c['xy']));f.SetOrientationDegrees(c.get('angle',0));f.Reference().SetLayer(p.F_Fab);f.Value().SetVisible(False)
 path=p.KIID_PATH()
 for u in [rootid,*paths[c['ref']]]:path.push_back(p.KIID(u))
 f.SetPath(path)
 for pad in f.Pads():
  n=c['pins'].get(pad.GetNumber())
  if n:pad.SetNet(b.FindNet(n))
 b.Add(f)
for f in b.GetFootprints():
 if f.GetReference() not in {c['ref'] for c in new}|set(moves):continue
 for t in list(b.GetTracks()):
  if not isinstance(t,p.PCB_VIA) and t.GetLayer()!=p.F_Cu:continue
  if any(pad.GetNetCode()!=t.GetNetCode() and pad.GetEffectiveShape(p.F_Cu).Collide(t.GetEffectiveShape(p.F_Cu),mm(.16)) for pad in f.Pads()):removed.append(t.m_Uuid.AsString());detached.append(t);b.Remove(t)
b.GetTitleBlock().SetRevision('C3 WORKING')
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(R/'jmr_carrier_c2.kicad_pcb'),b)
(R/'review/c3-edit-log.json').write_text(json.dumps({'base':'../asic_carrier_m2_c2','new_refs':[c['ref'] for c in new],'moved_refs':moves,'removed_track_uuids':removed,'status':'UNROUTED CANDIDATE'},indent=2)+'\n')
print('C3 candidate:',len(new),'new/replaced components;',len(removed),'removed copper objects; routing/DRC required.')
