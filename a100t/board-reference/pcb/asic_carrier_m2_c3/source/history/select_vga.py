from pathlib import Path
import pcbnew as p
r=Path(__file__).resolve().parents[1]
name='Assmann_A-HDF_15_A-KG_T'
f=p.FootprintLoad('/usr/share/kicad/footprints/Connector_Dsub.pretty','DSUB-15-HD_Socket_Horizontal_P2.29x2.54mm_EdgePinOffset8.35mm_Housed_MountingHolesOffset10.89mm')
f.SetFPID(p.LIB_ID('JMR',name));f.SetValue('A-HDF 15 A-KG/T')
f.SetLibDescription('Assmann ASS 4897 CO rev14 pp3-4. Female 15 positions: 2.29x2.54 PCB pitch; B24.99; H7.04; 1.00 signal drills; 3.40 mounting drills; mounting row 11.43 mm behind PCB edge. Derived from KiCad female numbering; verify first article.')
for pad in f.Pads():
 if pad.GetNumber()=='0':
  x=p.ToMM(pad.GetPosition().x)
  if x<0:pad.SetPosition(p.VECTOR2I(p.FromMM(-16.805),p.FromMM(2.54)))
  pad.SetDrillSize(p.VECTOR2I(p.FromMM(3.4),p.FromMM(3.4)));pad.SetSize(p.VECTOR2I(p.FromMM(4.4),p.FromMM(4.4)))
f.Reference().SetLayer(p.F_Fab)
p.FootprintSave(str(r/'library/JMR.pretty'),f)
# Do not present the generic housing model as exact Assmann geometry.
import sys
sys.path.insert(0,str(r.parent/'asic_carrier_rev_c/source'))
from sexpr import parse,dump
path=r/'library/JMR.pretty'/(name+'.kicad_mod');doc=parse(path.read_text());doc[:]=[x for x in doc if not isinstance(x,list) or x[0]!='model'];path.write_text(dump(doc))
