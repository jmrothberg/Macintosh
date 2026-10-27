"""Reproducible native fabrication plots and exact-MPN assembly documents."""
from pathlib import Path
import pcbnew as p,json,csv,subprocess,collections,sys
R=Path(__file__).resolve().parents[1];card=R/'jmr_a200t_hyperram_d1.kicad_pcb';panel=R/'manufacturing/panel/M2_A200T_64MB_D1_panel.kicad_pcb';parts=json.loads((R/'source/components.json').read_text());by={c['ref']:c for c in parts};skip={'J1','TP1','TP2','LOGO1'}
layers=['F.Cu','In1.Cu','In2.Cu','In3.Cu','In4.Cu','In5.Cu','In6.Cu','B.Cu','F.Mask','B.Mask','F.Paste','B.Paste','F.SilkS','B.SilkS','Edge.Cuts']
def run(args):subprocess.run(['kicad-cli',*map(str,args)],check=True,stdout=subprocess.DEVNULL)
def maker(mpn):
 for prefix,name in [('XC7','AMD'),('S80','Infineon'),('TPS','Texas Instruments'),('TLV','Texas Instruments'),('W25','Winbond'),('XAL','Coilcraft'),('2R5','Panasonic'),('TSW','Samtec'),('APT','Kingbright'),('RC0402','Yageo'),('CL','Samsung Electro-Mechanics')]:
  if mpn.startswith(prefix):return name
 raise AssertionError(mpn)
def package(mpn):
 if mpn.startswith(('RC0402','CL05')):return '0402'
 if mpn.startswith('CL10'):return '0603'
 if mpn.startswith('CL21'):return '0805'
 if mpn.startswith('XC7'):return 'FBG484, 23x23mm, 1.0mm pitch'
 if mpn.startswith('S80'):return '24-BGA, 6x8mm, 1.0mm pitch'
 if mpn.startswith('TPS'):return 'RTE16 VQFN, 3x3mm, exposed pad'
 if mpn.startswith('TLV'):return 'DBV SOT-23-5'
 if mpn.startswith('W25'):return 'SOIC-8, 208mil body'
 if mpn.startswith('XAL'):return 'XAL5030, 5.28x5.48mm'
 if mpn.startswith('2R5'):return 'TPF D3L, 7.3x4.3mm'
 if mpn.startswith('TSW-102'):return '1x02 THT, 2.54mm pitch'
 if mpn.startswith('TSW-106'):return '1x06 THT, 2.54mm pitch'
 if mpn.startswith('APT'):return 'LED 0603, 1.6x0.8mm'
 raise AssertionError(mpn)
for kind,path,shift,aux in [('card',card,[0,0],[-5,44]),('panel',panel,[17,20],[0,80])]:
 b=p.LoadBoard(str(path));folder=R/'manufacturing'/kind;g=folder/'gerbers';g.mkdir(parents=True,exist_ok=True);a=folder/'assembly';a.mkdir(exist_ok=True)
 run(['pcb','export','gerbers','--layers',','.join(layers),'--use-drill-file-origin','--precision','6','--output',str(g)+'/',path])
 run(['pcb','export','drill','--format','excellon','--drill-origin','plot','--excellon-units','mm','--excellon-separate-th','--generate-map','--map-format','svg','--generate-report','--report-path',g/'drill-report.txt','--output',str(g)+'/',path])
 run(['pcb','export','ipcd356','--output',g/'electrical-test.ipc',path])
 (g/'plot-transform.json').write_text(json.dumps(dict(source_card=str(card.resolve()),native_board=str(path.resolve()),card_translation_mm=shift,aux_origin_mm=aux,formula='Gerber X = card X + translation X - aux X; Gerber Y = aux Y - card Y - translation Y',units='mm'),indent=2)+'\n')
 rows=[];orient=[];groups=collections.defaultdict(list)
 for f in sorted(b.GetFootprints(),key=lambda q:q.GetReference()):
  ref=f.GetReference()
  if ref not in by or ref in skip:continue
  c=by[ref];x,y=[p.ToMM(z) for z in f.GetPosition()];body_y=y+(1.27 if ref=='J2' else 6.35 if ref=='J3' else 0)
  rows.append(dict(Designator=ref,MidX=f'{x-aux[0]:.6f}',MidY=f'{aux[1]-body_y:.6f}',Layer='Bottom' if f.IsFlipped() else 'Top',Rotation=f'{f.GetOrientationDegrees()%360:.6f}'))
  pin='A1' if ref=='U1' else 'A2' if ref=='U6' else '1';pad=next(q for q in f.Pads() if q.GetNumber()==pin);px,py=[p.ToMM(z) for z in pad.GetPosition()]
  orient.append(dict(Designator=ref,MPN=c['mpn'],Layer=rows[-1]['Layer'],BodyX_mm=rows[-1]['MidX'],BodyY_mm=rows[-1]['MidY'],Pin=pin,PinX_mm=f'{px-aux[0]:.6f}',PinY_mm=f'{aux[1]-py:.6f}',Mark='Missing A1 ball site at card (32,23); A2 ball shown' if ref=='U6' else 'A1 corner' if ref=='U1' else 'Positive stripe' if ref in ['C84','C85'] else 'Cathode' if ref.startswith('D') else 'Square pin-1 pad; trim tails <=0.6mm' if ref in ['J2','J3'] else 'Nonpolar; 180-degree equivalent' if ref.startswith(('R','C','L')) else 'Pin-1 dot / package drawing'))
  groups[(c['mpn'],maker(c['mpn']),str(f.GetFPID().GetLibItemName()))].append(ref)
 assert len(rows)==137 and len({q['Designator'] for q in rows})==137
 for name,records in [('CPL.csv',rows),('orientation-audit.csv',orient)]:
  with (a/name).open('w',newline='') as file:w=csv.DictWriter(file,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
 bom=[{'Comment':mpn,'Designator':','.join(refs),'Footprint':fp,'Manufacturer':man,'Manufacturer Part Number':mpn,'Quantity':len(refs)} for (mpn,man,fp),refs in sorted(groups.items())]
 # Group by exact MPN and package family; per-reference custom-library names
 # remain available in the native project and orientation audit.
 regroup=collections.defaultdict(list)
 for f in b.GetFootprints():
  if f.GetReference() in by and f.GetReference() not in skip:regroup[by[f.GetReference()]['mpn']].append(f.GetReference())
 bom=[{'Comment':mpn,'Designator':','.join(sorted(refs)),'Footprint':package(mpn),'Manufacturer':maker(mpn),'Manufacturer Part Number':mpn,'Quantity':len(refs)} for mpn,refs in sorted(regroup.items())]
 with (a/'BOM.csv').open('w',newline='') as file:w=csv.DictWriter(file,fieldnames=list(bom[0]));w.writeheader();w.writerows(bom)
 print(kind,'fabrication plots and 137 assembly positions exported',flush=True)
subprocess.run(['/usr/bin/python3',str(R/'source/export_assembly_views.py')],check=True)
import os;os._exit(0)
