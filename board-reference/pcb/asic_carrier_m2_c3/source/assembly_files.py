"""Export five-board purchasing/placement files from the final native PCB."""
from pathlib import Path
import sys,json,csv,collections,subprocess,pcbnew as p
r=Path(__file__).resolve().parents[1];board=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
b=p.LoadBoard(str(board));fs={f.GetReference():f for f in b.GetFootprints()}
parts=[c for c in json.loads((r/'source/selected-parts.json').read_text()) if c['kind']!='testpoint' and not c.get('dnp')]
assert not {'R97'} & {c['ref'] for c in parts}
subprocess.run(['kicad-cli','pcb','export','pos','--format','csv','--units','mm','--side','both','--use-drill-file-origin','-o',str(out/'kicad-positions.csv'),str(board)],check=True)
positions={c['Ref']:c for c in csv.DictReader((out/'kicad-positions.csv').open())}
with (out/'CPL.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['Designator','Mid X','Mid Y','Layer','Rotation'])
 for c in parts:
  assert fs[c['ref']].GetValue()==c['value'],c['ref']
  q=positions[c['ref']];w.writerow([c['ref'],q['PosX']+'mm',q['PosY']+'mm','Top' if q['Side']=='top' else 'Bottom',q['Rot']])
groups=collections.defaultdict(list)
for c in parts:groups[(c['mpn'],c['manufacturer'],c['footprint'],c['lcsc'],c['value'])].append(c['ref'])
with (out/'BOM.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['Comment','Designator','Footprint','LCSC Part #','Manufacturer','MPN','Quantity per board','Installed quantity for 5'])
 for (mpn,mfr,fp,lcsc,value),refs in groups.items():w.writerow([value,','.join(refs),fp,lcsc,mfr,mpn,len(refs),len(refs)*5])
(out/'DNP.csv').write_text('Designator,Reason\nR97,No divider with fixed core supervisor\n')
report={'assembled_boards':5,'positions_per_board':len(parts),'total_installed_parts':5*len(parts),'BOM_lines':len(groups),'DNP':['R97'],'global_sourcing':[c['ref'] for c in parts if not c['lcsc']],'stock_reserved':False}
(out/'assembly-summary.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
