"""Generate an UNROUTED C2 starting design, including USB host and status LEDs.

Do not run over the finished routed board without a backup. Routing, branding
and final assembly text are preserved in the authoritative root PCB; the
incremental status revision is recorded by add_status_leds.py.
"""
from pathlib import Path
import sys, types, shutil, json
import pcbnew as p
R=Path(__file__).resolve().parents[1]
OLD=R.parent/'asic_carrier_rev_c'
sys.path.insert(0,str(OLD/'source'))
import design as d
from sexpr import parse,dump,child,children,Q
mm=p.FromMM
def v(x,y):return p.VECTOR2I(mm(x),mm(y))
lib=R/'library/JMR.pretty';lib.mkdir(parents=True,exist_ok=True)
by={c['ref']:c for c in d.PARTS}
# Join ASIC physical pad numbers to the published card's edge-contact nets.
card=p.LoadBoard(str(R/'sources/chipfoundry-card.kicad_pcb'))
cf={f.GetReference():f for f in card.GetFootprints()}
asic_net={x.GetNumber():x.GetNetname() for x in cf['U1'].Pads() if x.GetNumber()}
edge_net={x.GetNumber():x.GetNetname() for x in cf['J1'].Pads() if x.GetNumber().isdigit()}
old=by['U5']; net_map={}; rows=[]
for pin,net in asic_net.items():
    if net.startswith('unconnected-'):continue
    jmr=old['pins'][pin]
    assert net not in net_map or net_map[net]==jmr,(net,jmr,net_map.get(net))
    net_map[net]=jmr
m2pins={pin:net_map.get(net) for pin,net in edge_net.items()}
m2pins.update(A1='GND',A2='GND')
for pin,net in sorted(edge_net.items(),key=lambda z:int(z[0])):
    rows.append(dict(m2_pin=pin,card_net=net,asic_pins=','.join(k for k,v in asic_net.items() if v==net),board_net=m2pins[pin] or 'NC'))
import csv
with (R/'review/m2-pin-map.csv').open('w') as o:
    w=csv.DictWriter(o,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
# The socket is passive. ASIC signal directions remain documented in the mapping.
old.update(value='CHIPFOUNDRY ASIC M.2 KEY E',mpn='2199230-4',footprint='JMR:M.2-CONNECTOR-E',pins=m2pins,names={k:v or 'NC' for k,v in m2pins.items()},types={},kind='connector',note='Assemble Key E socket empty. ChipFoundry custom card pinout ONLY; not Wi-Fi, NVMe or general MicroMod. Install ASIC card with all external power removed. Retention hardware requires mechanical review.')
# Keep additional carrier bypasses, but identify the card already has local bypassing.
for c in d.PARTS:
    if c['ref'] in ['C'+str(i) for i in range(10,19)]:c['note']='Additional carrier rail bypass near M.2 socket; local ASIC bypass capacitors are on supplied daughtercard.'
d.part('H5','M.2 CARD RETENTION','Mounting_Wuerth:Mounting_Wuerth_WA-SMSI-M2_H3mm_9774030243',{1:'GND'},[104.0097,65.7725],'02_asic',mpn='9774030243R',note='Wurth 3 mm M2 SMT standoff. TE socket card underside reference 2.94 mm; 3 mm support. Supply M2 x 3 mm pan-head screw. 3 mm NPTH and 5.3 mm annular solder land per manufacturer. Verify physical card fit on first article.',kind='connector')
by['U11'].update(pins={'1':'GND','2':'V5','4':'ISO_5V','6':'ISO_GND'},names={'1':'VIN_MINUS','2':'VIN_PLUS','4':'VOUT_PLUS','6':'VOUT_MINUS'})
by['J3'].update(mpn='A-HDF 15 A-KG/T',footprint='JMR:Assmann_A-HDF_15_A-KG_T',note='Assmann ASS 4897 CO rev14: 2.29 x 2.54 PCB pitch, mounting pitch 24.99, mounting row 11.43 behind edge. Female VGA with 4-40 screwlocks.')
by['J8'].update(footprint='Connector_JST:JST_PH_S4B-PH-K_1x04_P2.00mm_Horizontal',mpn='S4B-PH-K-S(LF)(SN)',value='I2C JOYSTICK')
by['F1']['pins']['2']='V5_FUSED';by['D1']['pins']['1']='V5_FUSED'
sec='10_power_switch'
d.part('SW2','POWER ON / OFF','Button_Switch_THT:SW_CK_JS202011CQN_DPDT_Straight',
       {1:'V5_FUSED',2:'POWER_ENABLE',3:'GND',4:None,5:None,6:None},[28,52],sec,'JS202011CQN',
       'C&K DPDT slide; only control current. Pin 2 common: 1-2 ON, 2-3 OFF. Spare pole unused. Verify actuator direction on first article.',kind='switch',names={1:'ON',2:'COMMON',3:'OFF',4:'UNUSED',5:'UNUSED',6:'UNUSED'})
d.part('U22','TPS22918DBVR',d.SOT6,{1:'V5_FUSED',2:'GND',3:'POWER_ENABLE',4:'POWER_CT',5:'POWER_QOD',6:'V5'},[37,52],sec,'TPS22918DBVR',
       '5.5 V max, 2 A load switch; no current limiting/reverse blocking. CT sets soft start; input fuse retained.',
       names={1:'VIN',2:'GND',3:'ON',4:'CT',5:'QOD',6:'VOUT'},types={1:'power_in',2:'power_in',3:'input',4:'passive',5:'passive',6:'power_out'})
d.resistor('R90','100k','POWER_ENABLE','GND',[37,57],sec)
d.resistor('R91','100','POWER_QOD','V5',[42,57],sec)
d.cap('C90','1u','V5_FUSED','GND',[33,48],sec)
d.cap('C91','10n','POWER_CT','GND',[41,49],sec,note='0603 X7R, 25 V, 10%; nominal 26.55 ms rise at 5 V per TI table. Verify loaded startup.')
d.cap('C92','1u','V5','GND',[43,53],sec)
assert len({c['ref'] for c in d.PARTS})==len(d.PARTS)
sys.path.insert(0,str(R/'source'))
from usb_keyboard_c2 import apply as add_usb_keyboard
add_usb_keyboard(d)
from status_leds_c2 import apply as add_status_leds
add_status_leds(d)
from parts_c2 import apply as select_parts
select_parts(d.PARTS)
# Use the established schematic generator. Disable its old placement/plane pass.
src=(OLD/'source/build.py').read_text()
src=src.replace("NAME='jmr_carrier_c0'","NAME='jmr_carrier_c2'")
src=src.replace("if lib=='JMR':f=custom_pmod();f.SetFPID(pcb.LIB_ID(\"JMR\",fp));pcb.FootprintSave(str(libdir),f)",
    "if lib=='JMR':\n            if fp=='PMOD_2x12_RowNumbered':\n                f=custom_pmod();f.SetFPID(pcb.LIB_ID('JMR',fp));pcb.FootprintSave(str(libdir),f)")
# All socket contacts must match the actual reference footprint.
src=src.replace("['V5','GND','VDD_IO','VDD_CORE','CONSOLE_VBUS']", "['V5_FUSED','GND','VDD_IO','VDD_CORE','CONSOLE_VBUS']")
# Identify the C0 packing block by its occupied list, stopping before settings.
start=src.index('    occupied=')
end=src.index('    settings=board.GetDesignSettings()',start)
src=src[:start]+src[end:]
start=src.index('    mainplane=');end=src.index('    # KiCad project',start)
src=src[:start]+"    pcb.SaveBoard(str(ROOT/(NAME+'.kicad_pcb')),board)\n"+src[end:]
ns={'__name__':'c1_generator'};exec(compile(src,str(OLD/'source/build.py'),'exec'),ns);ns['ROOT']=R;ns['run']()
# Root sheet and revision identify the current deliverable without stale claims.
for path in R.glob('*.kicad_sch'):
    doc=parse(path.read_text());child(child(doc,'title_block'),'rev')[1]=Q('C2 M.2 REVIEW')
    if path.stem=='jmr_carrier_c2':child(doc,'text')[1]=Q('JMR BASIC COMPUTER / C2 M.2 CARRIER\nChipFoundry QFN daughtercard via custom Key E pinout.\nU5: TE 2199230-4 socket, assemble EMPTY.\nNo QFN clamp. Card insertion/removal with all power disconnected.\n\nREVIEW ONLY: UNROUTED, NOT FOR FABRICATION.\nRetain USB-C power, audio, VGA, PS/2, SD and joystick.\nRetention hardware and exact delivered card revision need verification.\nSee docs/M2_TRANSITION.md and review/m2-pin-map.csv.')
    path.write_text(dump(doc))
b=p.LoadBoard(str(R/'jmr_carrier_c2.kicad_pcb'))
for item in list(b.GetDrawings()):
    if isinstance(item,p.PCB_TEXT):b.Remove(item)
byf={f.GetReference():f for f in b.GetFootprints()}
poses={'J1':(35,21.65,180),'J2':(65.5,30.99,180),'J3':(105.685,31.97,180),'J4':(150,21.389204,180),
       'J5':(120,123,0),'J8':(177.75,88,90),'J9':(85.9,126.8,180),'J7':(171,62,90),
       'U5':(100,86,0),'H5':(104.0097,65.7725,0),'J6':(133,104,90),'Y1':(69,53,0),'SW1':(55,122,0),'SW2':(27,52,0),
       'JP2':(43,78,90),'JP3':(53,78,90),'JP1':(63,102,90)}
for ref,(x,y,a) in poses.items():byf[ref].SetOrientationDegrees(a);byf[ref].SetPosition(v(x,y))
def bbox(f):
    z=f.GetBoundingBox(False,False);return tuple(p.ToMM(x) for x in (z.GetX(),z.GetY(),z.GetRight(),z.GetBottom()))
def clash(a,z):return a[0]<z[2] and a[2]>z[0] and a[1]<z[3] and a[3]>z[1]
fixed=set(poses)|{x for x in byf if x.startswith('H')}
reserved=[(78,52,122,99),(155,29,183,69),(158,77,183,94),(23,72,65,96),(53,97,76,111),(23,46,35,60),(47,115,66,131),
          (25,33,46,38),(52,34,76,38),(96,33,121,38),(138,30,160,35),(106,108,134,113),(78,108,98,113)]
occupied=[bbox(byf[x]) for x in fixed]+reserved
for f in sorted((f for r,f in byf.items() if r not in fixed),key=lambda f:-(bbox(f)[2]-bbox(f)[0])*(bbox(f)[3]-bbox(f)[1])):
    ox,oy=p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)
    offsets=sorted([(dx,dy) for dx in range(-120,121,2) for dy in range(-100,101,2)],key=lambda z:z[0]**2+z[1]**2)
    for dx,dy in offsets:
        f.SetPosition(v(ox+dx,oy+dy));q=bbox(f);q=(q[0]-.4,q[1]-.4,q[2]+.4,q[3]+.4)
        if q[0]<20 or q[1]<33 or q[2]>182 or q[3]>129:continue
        if not any(clash(q,z) for z in occupied):occupied.append(q);break
    else:raise RuntimeError('Placement full: '+f.GetReference())
for f in b.GetFootprints():f.Reference().SetLayer(p.F_Fab);f.Value().SetVisible(False)
labels=[];lines=[]
def text(s,x,y,size=1,align='center'):
    t=p.PCB_TEXT(b);t.SetText(s);t.SetPosition(v(x,y));t.SetTextSize(v(size,size));t.SetTextThickness(mm(.15));t.SetLayer(p.F_SilkS)
    t.SetHorizJustify({'left':p.GR_TEXT_H_ALIGN_LEFT,'right':p.GR_TEXT_H_ALIGN_RIGHT,'center':p.GR_TEXT_H_ALIGN_CENTER}[align]);b.Add(t)
    labels.append(dict(text=s,x=x,y=y,size=size,align=align))
def line(x1,y1,x2,y2):
    z=p.PCB_SHAPE(b);z.SetShape(p.SHAPE_T_SEGMENT);z.SetStart(v(x1,y1));z.SetEnd(v(x2,y2));z.SetLayer(p.F_SilkS);z.SetWidth(mm(.15));b.Add(z);lines.append([x1,y1,x2,y2])
names={1:'OUT0',2:'OUT1',3:'OUT2',4:'OUT3',5:'ISO GND',6:'ISO 3V3',7:'SCL',8:'SDA',9:'OUT4',10:'OUT5',11:'GND',12:'3V3',13:'IN0',14:'IN1',15:'IN2',16:'IN3',17:'ISO GND',18:'ISO 3V3',19:'OUT6',20:'OUT7',21:'NC',22:'NC',23:'GND',24:'3V3'}
for pad in byf['J7'].Pads():
    n=int(pad.GetNumber());x,y=p.ToMM(pad.GetPosition().x),p.ToMM(pad.GetPosition().y)
    text(f'{n} {names[n]}' if n>12 else f'{names[n]} {n}',x+(1.8 if n>12 else -1.8),y,.85,'left' if n>12 else 'right')
text('J7 GPIO / I2C',170,31,1.1);text('OUT = FROM BOARD',169,66,.85)
text('IN = TO BOARD',169,68,.85)
for pad in byf['J8'].Pads():
    if pad.GetNumber():
        n=int(pad.GetNumber());text(f'{n} '+{1:'+3V3',2:'GND',3:'SCL',4:'SDA'}[n],173,p.ToMM(pad.GetPosition().y),1,'right')
text('J8 JOYSTICK I2C',169,79,1);text('3.3V ONLY',169,92,1)
for s,x,y in [('USB-C 5V POWER',35,35),('USB KEYBOARD',64,36),('VGA MONITOR',109,35),('USB CONSOLE',150,32),('microSD',120,110.5),('AUDIO OUT',86,110.5),('SW1 RESET',58,116.5),('SW2 POWER',29.5,47.5)]:text(s,x,y,1)
text('ON',25.5,57.8,1);text('OFF',33.5,57.8,1)
text('CPU SPEED / MHz',44,73,1.1);text('JP2',44.27,75.5);text('JP3',54.27,75.5)
# Each pair graphic is a top view of the two header pins: bridge BOTH pins.
for row,(j2,j3,rate) in enumerate([(0,0,'8.333 DEFAULT'),(0,1,'6.25'),(1,1,'3.125'),(1,0,'12.5 OC')]):
    yy=82+row*2.5
    for xx,on in [(28,j2),(34,j3)]:
        for px in (xx,xx+2):
            z=p.PCB_SHAPE(b);z.SetShape(p.SHAPE_T_CIRCLE);z.SetCenter(v(px,yy));z.SetEnd(v(px+.28,yy));z.SetLayer(p.F_SilkS);z.SetWidth(mm(.15));b.Add(z)
        if on:
            for a,c in [((xx-.6,yy-.65),(xx+2.6,yy-.65)),((xx+2.6,yy-.65),(xx+2.6,yy+.65)),((xx+2.6,yy+.65),(xx-.6,yy+.65)),((xx-.6,yy+.65),(xx-.6,yy-.65))]:line(*a,*c)
    text(rate,39,yy,.9,'left')
text('JP2   JP3',32,80,.85);text('BOX = SHUNT BOTH PINS',44,92.5,.85);text('POWER OFF TO CHANGE',44,94.5,.85)
text('JP1 UART SELECT',65,98,1)
for pad in byf['JP1'].Pads():text(pad.GetNumber(),p.ToMM(pad.GetPosition().x),104.5,.85)
text('1-2 KBD (DEFAULT)',65,107,.85);text('2-3 USB CONSOLE',65,109,.85)
text('CHIPFOUNDRY ASIC CARD',100,55,1.1);text('M.2 KEY E / CUSTOM PINOUT',100,58,.9)
text('POWER OFF TO CHANGE CARD',100,97,.8)
# Off-board connector bodies belong on F.Fab, not printed beyond the PCB.
# Drop only footprint silk segments that cross the board-edge printing margin.
held=[]
for ref in ['J1','J2','J3','J4','J5','J8','J9']:
    f=byf[ref]
    for item in list(f.GraphicalItems()):
        if item.GetLayer()!=p.F_SilkS:continue
        q=item.GetBoundingBox();bounds=[p.ToMM(z) for z in (q.GetX(),q.GetY(),q.GetRight(),q.GetBottom())]
        if bounds[0]<18.6 or bounds[1]<18.6 or bounds[2]>183.4 or bounds[3]>131.4:
            held.append(item);f.Remove(item)
    pos=f.GetPosition();angle=f.GetOrientationDegrees()
    f.SetOrientationDegrees(0);f.SetPosition(v(0,0));p.FootprintSave(str(lib),f)
    f.SetOrientationDegrees(angle);f.SetPosition(pos)
# Published socket silk intersects its own pad clearances: retain it as assembly geometry.
for ref in ['U5','H5']:
    f=byf[ref]
    if ref=='U5':
        for item in f.GraphicalItems():
            if item.GetLayer()==p.F_SilkS:item.SetLayer(p.F_Fab)
    pos=f.GetPosition();angle=f.GetOrientationDegrees()
    f.SetOrientationDegrees(0);f.SetPosition(v(0,0));p.FootprintSave(str(lib),f)
    f.SetOrientationDegrees(angle);f.SetPosition(pos)
b.BuildConnectivity();p.SaveBoard(str(R/'jmr_carrier_c2.kicad_pcb'),b)
(R/'review/label-geometry.json').write_text(json.dumps({'text':labels,'lines':lines,'gpio_names':names},indent=2))
(R/'review/placement-status.json').write_text(json.dumps({'status':'M2_REVIEW_NOT_FOR_FAB','routing':'NOT DONE','socket_MPN':'2199230-4','assembly':'SOCKET EMPTY; INSTALL CARD AFTER ASSEMBLY','retention':'REFERENCE HOLE ONLY; HARDWARE REVIEW REQUIRED','external_connector_placements':poses},indent=2))
print('C2 saved: published M.2 socket contact map; unrouted review.')
