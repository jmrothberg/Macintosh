"""Append the LED sheet/components to a backed-up routed board; preserve old copper."""
from pathlib import Path
import sys,json,copy,shutil,math
import pcbnew as p
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R.parent/'asic_carrier_rev_c/source'))
import design as d
from sexpr import parse,dump,child,children,Q
import build as g
sys.path.insert(0,str(R/'source'))
from status_leds_c2 import apply
from parts_c2 import apply as select
d.PARTS=[];apply(d);new=select(d.PARTS);refs={c['ref'] for c in new}
base=R/'review/before-status-leds';b=p.LoadBoard(str(base/'jmr_carrier_c2.kicad_pcb'));root=parse((base/'jmr_carrier_c2.kicad_sch').read_text());rootid=child(root,'uuid')[1];sec='12_status_leds';sid=g.uid(sec)
libdir=R/'library/JMR.pretty';syms={};symbol_lib=parse((base/'JMR.kicad_sym').read_text())
for c in new:
 lib,fp=c['footprint'].split(':');c['local_fp']='JMR:'+fp
 if not (libdir/(fp+'.kicad_mod')).exists():shutil.copy2(Path('/usr/share/kicad/footprints')/(lib+'.pretty')/(fp+'.kicad_mod'),libdir/(fp+'.kicad_mod'))
 syms[c['ref']]=g.make_symbol(c);symbol_lib.append(syms[c['ref']][0])
(R/'library/JMR.kicad_sym').write_text(dump(symbol_lib))
# Compact the index's sheet boxes to fit a thirteenth page, preserving index text.
for i,s in enumerate(children(root,'sheet')):
 at=child(s,'at');dy=25+i*20-float(at[2]);at[2]=25+i*20
 for pr in children(s,'property'):child(pr,'at')[2]=float(child(pr,'at')[2])+dy
root.append(['sheet',['at',245,245],['size',120,16],['fields_autoplaced','yes'],['stroke',['width',.1524],['type','default']],['fill',['color',0,0,0,0]],['uuid',sid],g.property_('Sheetname','12 STATUS LEDS',245,243),g.property_('Sheetfile',sec+'.kicad_sch',245,262),['instances',['project',Q('jmr_carrier_c2'),['path',Q('/'+rootid),['page',Q('13')]]]]])
(R/'jmr_carrier_c2.kicad_sch').write_text(dump(root))
doc=['kicad_sch',['version','20250114'],['generator','eeschema'],['uuid',g.uid('doc'+sec)],['paper',Q('A3')],['title_block',['title',Q('BRING-UP INDICATORS')],['date',Q('2026-09-06')],['rev',Q('C2 LED')],['company',Q('JMR BASIC COMPUTER')],['comment',1,Q('Prototype: validate first assembly')]],['lib_symbols']]
ls=child(doc,'lib_symbols');col=0;y=32
for c in new:
 sym,ends,w,h=syms[c['ref']];sym=copy.deepcopy(sym);sym[1]=Q('JMR:'+sym[1]);ls.append(sym);height=max(20,2*h+17)
 if y+height>258:col+=1;y=32
 x=round((60+col*98)/1.27)*1.27;cy=round((y+h+7)/1.27)*1.27
 doc.append(['symbol',['lib_id',Q('JMR:P_'+c['ref'])],['at',x,cy,0],['unit',1],['exclude_from_sim','no'],['in_bom','yes'],['on_board','yes'],['dnp','no'],['uuid',g.uid(c['ref'])],g.property_('Reference',c['ref'],x,cy-h-5),g.property_('Value',c['value'],x,cy-h-2.5),g.property_('Footprint',c['local_fp'],x,cy,True),g.property_('MPN',c['mpn'],x,cy,True),g.property_('Manufacturer',c['manufacturer'],x,cy,True),g.property_('LCSC',c['lcsc'],x,cy,True),['instances',['project',Q('jmr_carrier_c2'),['path',Q('/'+rootid+'/'+sid),['reference',Q(c['ref'])],['unit',1]]]]])
 for pin,(px,py,ang) in ends.items():
  gx=round(x+px,3);gy=round(cy-py,3);net=c['pins'][pin]
  if net is None:doc.append(['no_connect',['at',gx,gy],['uuid',g.uid(c['ref']+pin+'nc')]])
  else:
   ox=round(gx+(-2.54 if px<0 else 2.54),3);doc.append(['wire',['pts',['xy',gx,gy],['xy',ox,gy]],['stroke',['width',0],['type','default']],['uuid',g.uid(c['ref']+pin+'wire')]])
   doc.append(['global_label',Q(net),['shape','bidirectional'],['at',ox,gy,0 if px<0 else 180],['effects',['font',['size',.85,.85]],['justify','right' if px<0 else 'left']],['uuid',g.uid(c['ref']+pin+'net')],g.property_('Intersheetrefs','${INTERSHEET_REFS}',ox,gy,True)])
 y+=height
note='POWER: switched 5 V present (green).\nRAILS OK: both main rails pass independent monitors (green).\nRESET: buffered ASIC RESET_N low (yellow).\n\nU25/U26 do not drive reset. MR tied high; CT open = 20 ms.\nRAILS OK remains on while manual reset is held, if rails are good.\nIndependent core divider preserves original reset sense loading.\n\nU24/U27 prevent LED current from loading monitor/reset outputs.\nAll status logic and reset LED use VDD_IO; Ioff limits back-drive.\nWith 3.3 V absent, RAILS OK / RESET cannot diagnose the board.\nPOWER alone does not establish that either ASIC rail is valid.\n\nCore threshold nominal 1.687 V; 3.3 V threshold nominal 3.07 V.\nThreshold tolerance and hysteresis apply; this is not a voltmeter.\nSee docs/STATUS_LEDS.md and saved TI datasheets.'
doc.append(['text',Q(note),['at',255,40,0],['effects',['font',['size',1.2,1.2]],['justify','left','top']],['uuid',g.uid('lednote')]])
(R/(sec+'.kicad_sch')).write_text(dump(doc))
# Add nets without renumbering any existing net or changing existing footprints/traces.
nets=b.GetNetsByName()
for name in sorted({n for c in new for n in c['pins'].values() if n}):
 if name not in nets:ni=p.NETINFO_ITEM(b,name);b.Add(ni)
nets=b.GetNetsByName();mm=p.FromMM;vec=lambda x,y:p.VECTOR2I(mm(x),mm(y))
def box(f):
 q=f.GetBoundingBox(False,False);return [p.ToMM(q.GetX()),p.ToMM(q.GetY()),p.ToMM(q.GetRight()),p.ToMM(q.GetBottom())]
def overlap(a,c,margin=0):return a[0]-margin<c[2] and a[2]+margin>c[0] and a[1]-margin<c[3] and a[3]+margin>c[1]
occupied=[box(f) for f in b.GetFootprints()];trackobs=[]
for t in b.GetTracks():
 if not isinstance(t,p.PCB_VIA) and t.GetLayer()!=p.F_Cu:continue
 sh=t.GetEffectiveShape(p.F_Cu);q=sh.BBox();bb=[p.ToMM(q.GetX()),p.ToMM(q.GetY()),p.ToMM(q.GetRight()),p.ToMM(q.GetBottom())];trackobs.append((sh,t.GetNetname(),bb))
placements={}
# Status LEDs and their resistors stay together near the power connector.
ordered=sorted(new,key=lambda c:(0 if c['ref'] in ['D9','D10','D11','R92','R93','R94'] else 1 if c['ref'].startswith('U') else 2))
for c in ordered:
 fp=c['footprint'].split(':')[1];f=p.FootprintLoad(str(libdir),fp);f.SetFPID(p.LIB_ID('JMR',fp));f.SetReference(c['ref']);f.SetValue(c['value']);f.Reference().SetLayer(p.F_Fab);f.Reference().SetTextSize(vec(.8,.8));f.Reference().SetTextThickness(mm(.12));f.Value().SetVisible(False)
 path=p.KIID_PATH()
 for u in [rootid,sid,g.uid(c['ref'])]:path.push_back(p.KIID(u))
 f.SetPath(path)
 for pad in f.Pads():
  name=c['pins'].get(pad.GetNumber())
  if name:pad.SetNet(nets[name])
 ox,oy=c['xy'];fixed=ox<60;found=False
 offsets=[(0,0)] if fixed else sorted([(i/2,j/2) for i in range(-18,19) for j in range(-30,31)],key=lambda q:q[0]**2+q[1]**2)
 for dx,dy in offsets:
  x,y=ox+dx,oy+dy
  if not fixed and not (124<x<141 and 57<y<94):continue
  f.SetPosition(vec(x,y));bb=box(f)
  if any(overlap(bb,q,.25) for q in occupied):continue
  bad=False
  for pad in f.Pads():
   shape=pad.GetEffectiveShape(p.F_Cu)
   if any(other!=pad.GetNetname() and overlap(bb,q,.2) and shape.Collide(sh,mm(.16)) for sh,other,q in trackobs):bad=True;break
  if bad:continue
  found=True;break
 if not found:raise RuntimeError('No safe position for '+c['ref'])
 if c['ref'] in ['D9','D10','D11']:f.Reference().SetPosition(vec(x+3.5,y))
 b.Add(f);occupied.append(box(f));placements[c['ref']]=[x,y,0];c['xy']=[x,y]
for text,y in [('POWER',23),('RAILS OK',28),('RESET',33)]:
 t=p.PCB_TEXT(b);t.SetText(text);t.SetLayer(p.F_SilkS);t.SetPosition(vec(47,y-2));t.SetTextSize(vec(.85,.85));t.SetTextThickness(mm(.13));b.Add(t)
for f in b.GetFootprints():
 if f.GetReference() in ['C96','C98','C39','C97']:
  x,y={'C96':(144,70),'C98':(144,72),'C39':(144,74),'C97':(126,76)}[f.GetReference()];f.Reference().SetPosition(vec(x,y))
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());out=R/'review/routing/led-pre-route.kicad_pcb';p.SaveBoard(str(out),b);out.with_suffix('.kicad_pro').write_bytes((base/'jmr_carrier_c2.kicad_pro').read_bytes())
parts=json.loads((base/'components.json').read_text());parts += new
# Keep the historical snapshot intact while applying the verified current order code.
for c in parts:
 if c['ref']=='F1':c['mpn']='1812L110/16DR'
(R/'source/components.json').write_text(json.dumps(parts,indent=2)+'\n');(R/'source/selected-parts.json').write_text(json.dumps(parts,indent=2)+'\n');(R/'review/status-led-placement.json').write_text(json.dumps(placements,indent=2)+'\n')
print('Added',len(new),'parts. Existing routed copper preserved. Positions:',placements)
