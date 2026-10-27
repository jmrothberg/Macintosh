"""Independent, dimension-based reconstruction versus EVERY embedded footprint.

The reference numbers below were transcribed from the visually inspected
manufacturer drawings listed in each record. Gerber verification is a separate
required release gate; this script does not infer that gate from PCB parity.
"""
from pathlib import Path
import pcbnew as p,json,math,hashlib
R=Path(__file__).resolve().parents[1]
b=p.LoadBoard(str(R/'jmr_a200t_hyperram_d2.kicad_pcb'))
parts={c['ref']:c for c in json.loads((R/'source/components.json').read_text())}
mm=lambda q:round(p.ToMM(q),6)
vec=lambda q:[mm(q.x),mm(q.y)]
def two(x,sx,sy):return {'1':[-x,0,sx,sy],'2':[x,0,sx,sy]}
def spec(f):
 ref=f.GetReference();c=parts.get(ref,{});mpn=c.get('mpn','')
 if mpn.startswith('RC0402'):
  return two(.51,.54,.64),dict(drawing='yageo-drawing-1.png',revision='Yageo RC0402 reference sheet; 2026-10-26 retrieval',dimensions='Body L 1.00 +/-0.05, W 0.50 +/-0.05, height 0.35 +/-0.05 mm; B1 0.20 +/-0.10 and B2 0.25 +/-0.10 are terminal lengths, not pitch. Land centers +/-0.51; inside gap 0.48; outside span 1.56 mm.',overlap='Short terminal worst-case longitudinal overlap >=0.10 mm; pad width 0.64 exceeds maximum body width 0.55. Nonpolar.')
 if mpn.startswith('CL05'):
  drawing={'CL05B104KO5NNNC':'cap-0402-01.png','CL05A474KP5NNNC':'semco-470nf-1.png','CL05C471JB5NNNC':'semco-470pf-1.png','CL05B103KO5NNNC':'semco-10nf-1.png'}[mpn]
  return two(.48,.56,.62),dict(drawing=drawing,revision='Samsung exact-P/N reference sheet; 2026-10-26 retrieval',dimensions='Body L 1.00 +/-0.05, W/T 0.50 +/-0.05 mm; BW 0.25 +/-0.10 is terminal length along L. Land center pitch 0.96, inside gap 0.40, outside span 1.52 mm.',overlap='Minimum terminal length 0.15 mm is fully covered at both L limits; maximum width 0.55 fits 0.62 mm pad. Nonpolar.')
 if mpn in ['CL10A106KP8NNNC','CL10A475KO8NNNC']:
  return two(.775,.9,.95),dict(drawing='cap-0603-1.png' if '106' in mpn else 'semco-4u7-1.png',revision='Samsung exact-P/N reference sheet; 2026-10-26 retrieval',dimensions='Body L 1.60 +/-0.10, W/T 0.80 +/-0.10 mm; BW 0.30 +/-0.20 is terminal length. Land center pitch 1.55, inside gap 0.65, outside span 2.45 mm.',overlap='Minimum BW 0.10 mm is fully covered at both L extremes. At BW maximum and L minimum, inner 0.075 mm of terminal is outside land but longitudinal overlap remains 0.425 mm. Maximum width 0.90 fits 0.95 mm pad. Nonpolar.')
 if mpn=='CL21A476MQYNNNE':
  return two(.95,1,1.45),dict(drawing='semco-47uf-1.png',revision='Samsung exact-P/N reference sheet; 2026-10-26 retrieval',dimensions='Body L 2.00 +/-0.20, W/T 1.25 +/-0.20 mm; BW 0.50 +0.20/-0.30 is terminal length. Land center pitch 1.90, inside gap 0.90, outside span 2.90 mm.',overlap='Minimum terminal length 0.20 mm is fully covered at both L extremes; maximum body width 1.45 equals land width. Nonpolar.')
 if mpn=='APT1608SGC':
  return two(.7875,.875,.95),dict(drawing='led-1.png',revision='Kingbright V22B 2023',dimensions='Body 1.60 x0.80, terminals 0.30 mm; drawing general tolerance +/-0.10 mm. Recommended 0.85 is INSIDE land gap, not center pitch. Used land centers +/-0.7875, gap 0.70, outside span 2.45 mm.',overlap='Worst longitudinal terminal overlap >=0.20 mm and transverse overlap >=0.70 mm. Pin 1 cathode, pin 2 anode; orientation recorded per instance.')
 if mpn.startswith('TSW-'):
  count=2 if ref=='J2' else 6
  return {str(i+1):[0,i*2.54,1.7,1.7] for i in range(count)},dict(drawing='header-body-2.png; header-length-6.png; header-land-1.png',revision='Samtec TSW body Rev DS; land drawing Rev A',dimensions='2.54 mm CENTER pitch; square post 0.64 mm; manufacturer recommended hole 1.02 mm. Used nominal finished drill 1.10 mm; standard +0.13/-0.08 mm process gives 1.02..1.23 mm, never below manufacturer recommendation. Post 0.64 SQ is a reference dimension (no invented terminal tolerance); nominal diagonal 0.9051 mm. Land 1.70 mm; annulus 0.30 nominal, >=0.235 at maximum hole.',overlap='PTH solder barrel, not an SMD terminal overlap. Pin 1 square pad; tails MUST be trimmed <=0.6 mm below PCB after soldering. No paste.')
 if mpn=='TLV75518PDBVR':
  d={str(i):[-1.1375 if i<=3 else 1.1375,[-.95,0,.95,.95,-.95][i-1],1.325,.6] for i in range(1,6)}
  return d,dict(drawing='ldo-package-44.png; ldo-package-45.png; ldo-package-46.png',revision='TI DBV0005A package drawing in current TLV755P datasheet',dimensions='Lead CENTER pitch 0.95 mm. Body 2.90 +/-0.10 by 1.60 +/-0.10 mm; overall lead span 2.60..3.00 mm; lead width 0.30..0.50, lead length 0.30..0.60 mm. Land centers +/-1.1375. Pads cover complete terminal interval at tolerance extremes.',overlap='Minimum longitudinal overlap >=0.30 mm; transverse overlap >=0.30 mm. Pin 1 IN, 2 GND, 3 EN, 4 NC (ground connection permitted), 5 OUT.')
 if mpn=='W25Q128JVSIQ':
  d={str(i):[-3.5875 if i<=4 else 3.5875,[-1.905,-.635,.635,1.905,1.905,.635,-.635,-1.905][i-1],1.625,.65] for i in range(1,9)}
  return d,dict(drawing='flash-drawing-68.png',revision='Winbond W25Q128JV Rev G 2019, 208-mil SOIC',dimensions='Body width 5.18..5.38; overall terminal span 7.70..8.10; lead CENTER pitch 1.27; terminal width 0.35..0.48 and terminal length 0.50..0.80 mm. Land center pitch across rows 7.175; outside span 8.80; inside gap 5.55 mm.',overlap='Minimum lead length 0.50 mm is fully covered at span extremes. Pad width 0.65 exceeds maximum lead width 0.48. Pin 1 CS#; counter-clockwise top-view numbering.')
 if mpn=='XC7A200T-1FBG484I':
  rows='A B C D E F G H J K L M N P R T U V W Y AA AB'.split()
  d={row+str(col+1):[col-10.5,i-10.5,.53,.53] for i,row in enumerate(rows) for col in range(22)}
  return d,dict(drawing='fbg484-266.png; bga-lands-337.png',revision='AMD UG475 v1.20 2024-03-13, FBG484 drawing and Table A-1',dimensions='Body 23 x23 mm; 22x22 grid; 1.00 mm CENTER pitch; ball diameter 0.50..0.70; ball position tolerance diameter 0.25 mm. AMD recommended copper diameter 0.53 and solder-mask opening 0.63 mm. Body height 2.14..2.54 mm.',overlap='Minimum 0.50 mm ball with worst radial center displacement 0.125 mm still overlaps 0.53 mm land by 0.39 mm along displacement axis. A1 local top-left; board rotation recorded; no mirrored bottom-view interpretation.')
 if mpn=='S80KS5122GABHI020':
  d={row+str(col+1):[col-2,i-2,.35,.35] for i,row in enumerate('ABCDE') for col in range(5) if (i,col)!=(0,0)}
  return d,dict(drawing='hr-current-48.png; hr-current-49.png',revision='Infineon S80KS5122 Rev *C 2025-06-13; package 002-15550 *B',dimensions='Body 6 x8 mm; 5x5 grid missing A1; 1.00 mm CENTER pitch. Balls 0.35/0.40/0.45 mm; position tolerance diameter 0.15 mm. Used copper diameter 0.35; mask opening 0.50 mm; maximum height 1.00 mm.',overlap='Minimum 0.35 mm ball with worst radial displacement 0.075 mm overlaps 0.35 mm land by 0.275 mm along displacement axis. A1 absent at local top-left; pin map independently checked.')
 if mpn=='TPS54618RTER':
  d={}
  for i in range(1,17):
   x,y=([-1.4, -.75+(i-1)*.5] if i<=4 else [-.75+(i-5)*.5,1.4] if i<=8 else [1.4,.75-(i-9)*.5] if i<=12 else [.75-(i-13)*.5,-1.4])
   d[str(i)]=[x,y,.6 if i<=4 or 9<=i<=12 else .24,.24 if i<=4 or 9<=i<=12 else .6]
  d['17']=[0,0,1.65,1.65];d['']=[0,0,1.51,1.51]
  return d,dict(drawing='tps54618-package-41.png; tps54618-package-42.png; tps54618-package-43.png',revision='TI RTE0016F, 4219119/A 03/2018 in TPS54618 Rev F',dimensions='Body 3 x3 mm; terminal CENTER pitch 0.50; terminals 0.18..0.30 wide, 0.30..0.50 long; EP 1.45..1.75 square. Manufacturer lands 0.60 x0.24, row-center offset 1.40; EP 1.65 square, mask 1.75; EP paste 1.51 square (83.75% area).',overlap='Terminal worst-case longitudinal overlap >=0.30 mm; transverse overlap >=0.18 mm. Pin 1 left uppermost, counter-clockwise TOP view. EP pin 17 GND. Five 0.20 mm thermal drills require filled/capped via-in-pad process; do not leave open paste-wicking holes.')
 if mpn=='XAL5030-801MEC':
  return two(1.655,1.18,4.7),dict(drawing='coilcraft-xal5030-4.png',revision='Coilcraft Doc 908-4, revised 2026-02-26',dimensions='Body 5.28 +/-0.20 x5.48 +/-0.20 mm, max height 3.10. Terminal width along X 1.00 +/-0.05; terminal INSIDE gap 2.31 +/-0.25; transverse terminal span 4.20 typical. Recommended land 1.18 x4.70; 3.31 is CENTER pitch, NOT outside span. Centers +/-1.655; inside land gap 2.13; outside land span 4.49 mm.',overlap='Worst longitudinal overlap >=0.915 mm using independent terminal width/gap extremes. Transverse 4.20 typical fits 4.70 land; no undocumented terminal tolerance invented. Stripe/short lead corresponds to SW pad 1.')
 if mpn=='2R5TPF680M6L':
  return two(3.05,2.1,2.8),dict(drawing='panasonic-tpf-1.png',revision='Panasonic TPF series 2026-04-24, D3L size',dimensions='Body 7.30 +/-0.30 x4.30 +/-0.20, height 2.80 +/-0.20 mm. Terminal length S 1.30 +/-0.20; terminal width W1 2.40 +/-0.10. Land center pitch 6.10; inside gap 4.00; outside span 8.20 mm.',overlap='Minimum terminal length 1.10 mm fully overlaps land at body-length extremes; terminal width maximum 2.50 fits 2.80 mm pad. Positive stripe pin 1 at local negative X; current board rotation 180 degrees places positive at global right.')
 if ref in ['TP1','TP2']:return {'1':[0,0,.6,.6]},dict(drawing='Bare PCB test pad; no assembled package',revision='D1',dimensions='0.60 mm exposed circular copper',overlap='Not an assembled part; no paste.')
 if ref=='J1':
  d={str(i):[(38-i)*.25,-1.27254 if i%2 else -1.524,.35,1.45 if i%2 else 1.95] for i in range(1,76) if not 24<=i<=31}
  return d,dict(drawing='socket-drawing-1.png; socket-drawing-2.png; socket-drawing-3.png',revision='TE C-2199230 Rev B3; working A100T D4 mating geometry preserved',dimensions='0.50 mm CENTER pitch per face; opposite-face contact staggering 0.25 mm. 67 positions; E-key excludes 24..31. Embedded original drawing quantization differs from ideal pitch by <=0.00254 mm. Motherboard solder-land drawing is NOT used as card land geometry.',overlap='Exact D4 contact copper and all net assignments retained; existing physical fit reported working by user. Individual mask expansion adjusted from 0.05 to 0.02 mm to retain >=0.10 mm green-mask webs. Unsoldered connector pads; paste removed from ALL fingers. Require nominal 0.8 mm card thickness within 0.72..0.88 mm; gold fingers.')
 raise AssertionError(('Unreviewed component',ref,mpn))

records=[];failures=[]
for f in sorted(b.GetFootprints(),key=lambda f:f.GetReference()):
 ref=f.GetReference()
 if ref=='LOGO1':continue
 expected,info=spec(f);actual={};errs=[]
 for a in f.Pads():
  n=a.GetNumber();pos=vec(a.GetFPRelativePosition());sz=vec(a.GetSize())
  x=[*pos,*sz];actual[n]=dict(local_center_mm=pos,copper_size_mm=sz,global_center_mm=vec(a.GetPosition()),net=a.GetNetname(),layers=[b.GetLayerName(i) for i in a.GetLayerSet().Seq()],mask_expansion_mm=mm(a.GetSolderMaskExpansion(p.B_Mask if f.IsFlipped() else p.F_Mask)),paste_margin_mm=vec(a.GetSolderPasteMargin(p.B_Paste if f.IsFlipped() else p.F_Paste)),drill_mm=vec(a.GetDrillSize()))
  if n not in expected or max(abs(aa-bb) for aa,bb in zip(x,expected.get(n,x)))>(.0026 if ref=='J1' else .000002):errs.append({'pin':n,'actual':x,'expected':expected.get(n)})
  if ref in ['J2','J3'] and vec(a.GetDrillSize())!=[1.1,1.1]:errs.append({'pin':n,'drill':'expected 1.10 mm'})
  if ref=='J1' and (a.IsOnLayer(p.F_Paste) or a.IsOnLayer(p.B_Paste)):errs.append({'pin':n,'paste':'Fingers must have no paste'})
 if set(actual)!=set(expected):errs.append({'pin_set':list(set(actual)^set(expected))})
 if errs:failures.append({'reference':ref,'errors':errs})
 records.append(dict(reference=ref,mpn=parts[ref]['mpn'],side='B' if f.IsFlipped() else 'F',rotation_degrees=f.GetOrientationDegrees(),position_mm=vec(f.GetPosition()),independent_land_reconstruction=expected,embedded_pads=actual,pcb_geometry_pass=not errs,**info))
result=dict(pcb_sha256=hashlib.sha256((R/'jmr_a200t_hyperram_d2.kicad_pcb').read_bytes()).hexdigest(),scope='Every assembled footprint plus bare connector/test-pad geometry; logo excluded',units='mm',method='Manufacturer drawings visually inspected; independent numerical reconstruction compared against every embedded pad; tolerances and dimension classifications explicit.',gerber_gate='PENDING independent copper/mask/paste export audit',records=records,failures=failures)
(R/'review/footprint-audit.json').write_text(json.dumps(result,indent=2)+'\n')
print('Footprints checked:',len(records),'failures:',len(failures))
for e in failures:print(e)
raise SystemExit(bool(failures))
