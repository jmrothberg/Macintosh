"""Exact purchasing selections. Catalog identifiers are evidence, not reserved stock."""
CAPS={
'100n':('CC0603KRX7R9BB104','YAGEO','C14663','50 V X7R 10%'),
'10n':('CL10B103KB8NNNC','Samsung Electro-Mechanics','C1589','50 V X7R 10%'),
'1u':('CL10A105KB8NNNC','Samsung Electro-Mechanics','C15849','50 V X5R 10%'),
'47n':('CL10B473KB8NNNC','Samsung Electro-Mechanics','','50 V X7R 10%'),
'10u':('CL21A106KAYNNNE','Samsung Electro-Mechanics','C15850','25 V X5R 10%'),
'22u':('CL21A226MAYNNNE','Samsung Electro-Mechanics','C602037','25 V X5R 20%'),
'4.7u':('CL21A475KOFNNNE','Samsung Electro-Mechanics','C1746','16 V X5R 10%'),
'100u':('EEEFK1C101P','Panasonic','','16 V 20%; polarized; 6.3 x 5.8 mm'),
'220u':('EEEFK1C221XP','Panasonic','','16 V 20%; polarized; 6.3 x 7.7 mm'),
'47u':('EEEFK1C470UR','Panasonic','','16 V 20%; polarized; 5 x 5.8 mm')}
RES={'0':'RC0603JR-070RL','1.07k':'RC0603FR-071K07L','2.15k':'RC0603FR-072K15L','4.32k':'RC0603FR-074K32L','31.6k':'RC0603FR-0731K6L','4.7k':'RC0603FR-074K7L','5.1k':'RC0603FR-075K1L'}
for v in ['10','100','536']:RES[v]='RC0603FR-07'+v+'RL'
for v in ['1k','10k','47k','100k']:RES[v]='RC0603FR-07'+v.upper()+'L'
RES['33']='RC0603FR-0733RL'
MANUFACTURERS={'U23':'WCH','J1':'Korean Hroparts','F1':'Littelfuse','D1':'Littelfuse','U1':'Diodes Incorporated','L1':'Bourns','U5':'TE Connectivity','Y1':'Abracon','SW1':'Omron','J4':'Molex','U4':'WCH','J3':'Assmann WSW','J5':'Hirose','U11':'TRACO Power','J8':'JST','J9':'Same Sky (formerly CUI Devices)','J2':'Molex','U3':'Lattice Semiconductor','H5':'Wurth Elektronik','SW2':'C&K'}
IDS={'U24':'C7836','U27':'C7836','U23':'C109472','H5':'C22431109','U5':'C2977809','J1':'C165948','U1':'C780769','U3':'C2943128','J9':'C4992459','D7':'C5875730','D6':'C5878944','D11':'C5878944'}
HEADERS={'JP1':3,'JP2':2,'JP3':2,'J6':4,'J10':4,'J11':6}
def apply(parts):
 for c in parts:
  ref=c['ref'];c['lcsc']='';c['manufacturer']=MANUFACTURERS.get(ref,'')
  if ref=='F1':c.update(mpn='1812L110/16DR',manufacturer='Littelfuse')
  elif ref.startswith('R'):
   c.update(mpn=RES[c['value']],manufacturer='YAGEO',note='0603, 0.1 W; 1% except zero-ohm link. '+c['note'].replace('0603, 1%, >=0.1 W; assembler to propose exact MPN',''))
   if c['value']=='10k':c['lcsc']='C98220'
  elif ref.startswith('C'):
   mpn,mfr,lcsc,spec=CAPS[c['value']];c.update(mpn=mpn,manufacturer=mfr,lcsc=lcsc,note=spec+'. '+c['note'])
  elif ref in HEADERS:c.update(mpn=f'TSW-1{HEADERS[ref]:02d}-07-G-S',manufacturer='Samtec')
  elif ref=='J7':c.update(mpn='TSW-112-07-G-D',manufacturer='Samtec',note='Symmetric unshrouded 2x12 header. PCB uses custom row-wise pin labels, not Samtec contact-number convention. Follow board labels.')
  elif ref in ['D5','D6','D7']:c.update(mpn={'D5':'APT2012SGC','D6':'APT2012SYCK','D7':'APT2012SURCK'}[ref],manufacturer='Kingbright')
  elif ref in ['D9','D10','D11']:c.update(manufacturer='Kingbright')
  elif ref.startswith('Q'):c.update(mpn='2N7002-7-F',manufacturer='Diodes Incorporated')
  elif c['mpn']=='USBLC6-2SC6':c['manufacturer']='STMicroelectronics'
  elif ref.startswith('U') and not c['manufacturer']:c['manufacturer']='Texas Instruments'
  c['lcsc']=IDS.get(ref,c['lcsc'])
  c['sourcing']='CATALOG_ID_VERIFY_STOCK' if c['lcsc'] else 'GLOBAL_SOURCING_QUOTE_REQUIRED'
  if c['kind']=='testpoint':c['sourcing']='PCB_COPPER_NO_PART'
  if ref=='U5':c['note']='TE 2199230-4 Key E, 4.2 mm height. Assemble socket EMPTY. Never substitute Key B 2199230-3 or Key M 1-2199230-4. Power off before inserting custom ChipFoundry card.'
 # Preserve reviewed stock replacements when regenerating purchasing records.
 from pathlib import Path
 import json
 catalog=json.loads((Path(__file__).parent/"catalog_codes.json").read_text())
 for c in parts:
  if c["mpn"] in catalog:
   c["lcsc"]=catalog[c["mpn"]]["lcsc"]
   c["sourcing"]="CATALOG_IDENTITY_VERIFIED_STOCK_PENDING"
 substitutions=json.loads((Path(__file__).parent/"stock_substitutions.json").read_text())["parts"]
 for c in parts:
  if c["ref"] in substitutions:
   c.update({k:v for k,v in substitutions[c["ref"]].items() if k in ["mpn","manufacturer","lcsc","footprint","local_fp","note"]})
   c["sourcing"]="LIVE_STOCK_CHECKED_NOT_RESERVED"
 return parts
if __name__=='__main__':
 from pathlib import Path
 import json,csv
 r=Path(__file__).resolve().parents[1];parts=apply(json.loads((r/'source/components.json').read_text()))
 (r/'source/selected-parts.json').write_text(json.dumps(parts,indent=2)+'\n')
 out=r/'review/procurement';out.mkdir(exist_ok=True)
 with (out/'parts.csv').open('w') as f:
  fields=['ref','value','mpn','manufacturer','lcsc','footprint','sourcing','note'];w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(c for c in parts if c['kind']!='testpoint')
 print('Selected',sum(c['kind']!='testpoint' for c in parts),'purchased positions')
