"""Build quote upload files; preserve source value/footprint and explicit purchasing codes."""
from pathlib import Path
import csv,json
r=Path(__file__).resolve().parents[1];o=r/'review';rows=list(csv.DictReader((o/'bom.csv').open()))
codes={'0402WGF6652TCE':'C29381','RC0402FR-0710KL':'C60490','RC0402FR-07100KL':'C60491','RC0402FR-074K7L':'C105871','RC0402FR-071KL':'C106235','APT1608SGC':'C5875754','XC7A100T-1CSG324C':'C1521768','TLV62569DBVR':'C141836','TLV75518PDBVR':'C2877863'}
for row in rows:
 if row['Reference']=='R1':row.update(MPN='0402WGF6652TCE',LCSC='C29381')
 if row['Reference'].startswith('C'):
  if row['Value']=='100n':row.update(MPN='CL05B104KO5NNNC',LCSC='C1525')
  elif row['Value']=='10u':row.update(MPN='CL10A106KP8NNNC',LCSC='C19702')
 if row['MPN'] in codes:row['LCSC']=codes[row['MPN']]
with (o/'jlc-bom.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['Comment','Designator','Footprint','LCSC Part #']);w.writerows([x['MPN'],x['Reference'],x['Footprint'],x['LCSC']] for x in rows)
positions=list(csv.DictReader((o/'cpl.csv').open()))
for x in positions:
 # KiCad header origins are pin 1; placement requires the physical body center.
 if x['Ref']=='J2':x.update(PosY='-3.470000',Rot='90')
 if x['Ref']=='J3':x.update(PosY='-8.350000',Rot='90')
 # JLC models put SOT23 pin 1 at lower right at zero; KiCad uses upper left.
 if x['Ref'] in ['U2','U4']:x['Rot']='180'
 # Supplier LED model marks anode; board cathodes are on the right.
 if x['Ref'] in ['D1','D2']:x['Rot']='0'
 # Supplier flash model has a quarter-turn offset from KiCad.
 if x['Ref']=='U5':x['Rot']='270'
with (o/'jlc-cpl.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['Designator','Mid X','Mid Y','Layer','Rotation']);w.writerows([x['Ref'],x['PosX']+'mm',x['PosY']+'mm',x['Side'],x['Rot']] for x in positions)
(o/'quote-parts.json').write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),'assembly positions')
