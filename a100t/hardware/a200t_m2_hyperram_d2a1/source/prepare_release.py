"""Verify frozen release evidence, document it, and package a single unambiguous panel FAB set.
Does not edit circuit geometry. Run only after native checks and both independent audits.
"""
from pathlib import Path
import json,hashlib,csv,re,zipfile,datetime
R=Path(__file__).resolve().parents[1]
# D2 adds process and physical-route gates absent from the earlier release.
for gate_name in ['d2-manufacturing-process.json','d2-physical-routing-audit.json']:
 gate_path=R/'review'/gate_name
 assert gate_path.exists() and json.loads(gate_path.read_text()).get('pass_all') is True, 'Unresolved D2 gate: '+gate_name
def read(rel):return json.loads((R/rel).read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(rel,obj):(R/rel).write_text(json.dumps(obj,indent=2)+'\n')
card=R/'jmr_a200t_hyperram_d2.kicad_pcb';panel=R/'manufacturing/panel/M2_A200T_64MB_D2_panel.kicad_pcb'
checks={};evidence=['review/inductor-substitution.json','review/d2a1-change-proof.json','review/jlc-placement-review.json','review/jlc-cpl-offset-audit.json','review/jlc-sourcing-codes.json']
assert read('review/inductor-substitution.json')['pass_all']
for name in ['d2-physical-routing-audit.json','return-path-audit.json','impedance-section-review.json']:
 assert read('review/'+name)['board_sha256']==sha(card),name
for rel in ['review/final-native-drc.json','review/final-panel-drc.json']:
 d=read(rel);assert not d['violations'] and not d['unconnected_items'] and not d.get('schematic_parity',[]),rel
 assert set(d['included_severities'])=={'error','warning','exclusion'}
 checks[rel]={'violations':0,'unconnected':0,'parity':len(d.get('schematic_parity',[])),'ignored_check_keys':[x['key'] for x in d['ignored_checks']]};evidence.append(rel)
erc=read('review/final-native-erc.json');assert len(erc['sheets'])==37 and all(not x['violations'] for x in erc['sheets'])
checks['ERC']={'sheets':37,'violations':0,'ignored_check_keys':[x['key'] for x in erc['ignored_checks']]};evidence.append('review/final-native-erc.json')
fpa=read('review/footprint-audit.json');assert len(fpa['records'])==140 and not fpa['failures'] and fpa['pcb_sha256']==sha(card)
checks['footprints']={'records':140,'failures':0}
for kind,pcb in [('card',card),('panel',panel)]:
 for name in ['land-aperture-audit','fabrication-audit']:
  rel=f'manufacturing/{kind}/{name}.json';d=read(rel);assert d['pass_all'] and not d['errors'],rel
  for item in d['files'].values():assert sha(Path(item['path']))==item['sha256'],item['path']
  if name=='fabrication-audit':assert d['native_board_sha256']==sha(pcb)
  checks[f'{kind}/{name}']=d.get('checks') if name=='fabrication-audit' else {'apertures_checked':d['apertures_checked']};evidence.append(rel)
 d=read(f'manufacturing/{kind}/gerbers/native-geometry.json')
 # Exact physical circuit population: no DNP or omitted headers.
 assembly=R/f'manufacturing/{kind}/assembly';cpl=list(csv.DictReader((assembly/'CPL.csv').open()));bom=list(csv.DictReader((assembly/'BOM.csv').open()))
 refs=[x['Designator'] for x in cpl];bomrefs=[z for x in bom for z in x['Designator'].split(',')]
 assert len(refs)==len(set(refs))==137 and sorted(refs)==sorted(bomrefs)
 assert sum(int(x['Quantity']) for x in bom)==137 and all(x['Manufacturer Part Number'] for x in bom)
 checks[f'{kind}/assembly']={'populated':137,'SMT':135,'PTH':2,'omitted_parts':0}
integration=read('review/integration-audit.json');assert integration['pass_all'] and not integration['errors'];checks['integration']=integration['checks'];evidence.append('review/integration-audit.json')
for proj in ['jmr_a200t_hyperram_d2.kicad_pro','manufacturing/panel/M2_A200T_64MB_D2_panel.kicad_pro']:
 ds=read(proj)['board']['design_settings'];assert ds['drc_exclusions']==[]
 for k,v in {'min_clearance':.1,'min_track_width':.1,'min_hole_clearance':.25,'min_via_diameter':.4,'min_through_hole_diameter':.2,'min_copper_edge_clearance':.2}.items():assert ds['rules'][k]>=v,(proj,k)
 for key in ['clearance','shorting_items','hole_clearance','track_width','unconnected_items','solder_mask_bridge']:assert ds['rule_severities'][key]=='error'
checks['DRC_exclusions']=[]
plan=read('source/io_plan.json')['assignments'];xdc=(R/'a200t_hyperram_pins.xdc').read_text();tcl=(R/'source/check_io.tcl').read_text();console=(R/'review/vivado-final-io-console.log').read_text();rpt=(R/'evidence/vivado-io-drc.rpt').read_text()
assert len(plan)==58 and 'Exiting Vivado' in console and not re.search(r'^ERROR:',console,re.M)
assert re.search(r'Checks found:\s+0(?:\s|$)',rpt) and 'BIVC-1 NSTD-1 UCIO-1' in rpt
for ball,net in plan.items():assert f'set_property PACKAGE_PIN {ball} [get_ports {{{net}}}]' in xdc
for net in ['HR_RWDS']+[f'HR_DQ{i}' for i in range(8)]:
 assert f'set_property DRIVE 8 [get_ports {{{net}}}]' in xdc and f'# set_property DRIVE 8 [get_ports {{{net}}}]' in console
assert xdc in tcl
checks['Vivado']={'signal_ports':58,'checks':['BIVC-1','NSTD-1','UCIO-1'],'violations':0,'scope':'Package/bank/IO voltage and drive; no implemented user design or timing closure'}
evidence+=['review/vivado-final-io-console.log','evidence/vivado-io.rpt','evidence/vivado-io-drc.rpt','a200t_hyperram_pins.xdc','source/check_io.tcl','source/io_plan.json']
fpa['gerber_gate']='PASS: every footprint copper/mask/paste aperture independently checked in final card AND panel fabrication plots; hashes bound in review/release-gate.json';write('review/footprint-audit.json',fpa);evidence.append('review/footprint-audit.json')
drawingfiles=sorted(set(re.findall(r'[A-Za-z0-9_.-]+\.png',' '.join(x.get('drawing','') for x in fpa['records']))))
assert all((R/'evidence'/x).is_file() for x in drawingfiles)
write('review/footprint-evidence-index.json',{'method':'Actual manufacturer dimensioned drawing extracts visually inspected; original source PDFs retained in working evidence directory. Exact drawing/revision/dimension classifications, overlap and orientation are in footprint-audit.json. 3D body models are not package-fit evidence.','drawings':{x:sha(R/'evidence'/x) for x in drawingfiles}})
paths=read('review/hyperbus-paths.json')['signals'];rw=paths['HR_RWDS']['equivalent_outer_mm'];dq=[paths[f'HR_DQ{i}']['equivalent_outer_mm'] for i in range(8)]
clock=abs(paths['HR_CK_P']['equivalent_outer_mm']-paths['HR_CK_N']['equivalent_outer_mm']) if 'HR_CK_P' in paths else None
print('Hyperbus signal keys',list(paths),flush=True)
if clock is None:
 keys=[x for x in paths if 'CK_' in x];assert len(keys)==2;clock=abs(paths[keys[0]]['equivalent_outer_mm']-paths[keys[1]]['equivalent_outer_mm'])
metrics={'max_DQ_to_RWDS_equivalent_outer_mm':max(abs(x-rw) for x in dq),'DQ_range_equivalent_outer_mm':max(dq)-min(dq),'clock_pair_equivalent_outer_mismatch_mm':clock,'initial_bringup_clock_MHz':50,'hardware_timing_qualified':False};assert metrics['max_DQ_to_RWDS_equivalent_outer_mm']<1.27 and clock<.508
write('review/final-routing-metrics.json',metrics);checks['Hyperbus_estimate']=metrics
release_date=datetime.datetime.now(datetime.timezone.utc).isoformat()
gate={'revision':'D2-A1','released_at_UTC':release_date,'pass_all':True,'hardware_tested':False,'order_submitted':False,'native_boards':{'card':sha(card),'panel':sha(panel)},'checks':checks,'evidence_sha256':{rel:sha(R/rel) for rel in evidence}}
write('review/release-gate.json',gate)
write('release_status.json',{'revision':'D2-A1','manufacturing_release':True,'hardware_tested':False,'order_submitted':False,'scope':'New A200T M.2 card only; A100T D4 and C3 motherboard preserved','memory_bytes':67108864,'outline_mm':[46,53],'nominal_thickness_mm':.8,'mounting':'Tape; no ASIC retention hole','power_interface':'Existing external two-wire 3.3 V input J2; no card supply net on J1; custom C3/D4 contact copper and pinout preserved','initial_HyperRAM_clock_MHz':50,'release_gate':'review/release-gate.json','limits':'Manufacturing checks complete. First-article electrical, mechanical, thermal and firmware tests remain. Implemented 50 MHz I/O probe passed; complete application controller and 200 MHz operation remain unqualified.'})
(R/'manufacturing/NOT_RELEASED.txt').unlink(missing_ok=True)
notes='''ASSEMBLY REVISION D2-A1: L1 is Coilcraft XAL5030-102MEC, 1.0 uH, JLC C5379798.
Supersedes original D2 BOM L1 XAL5030-801MEC. PCB geometry remains D2.
Use only the D2-A1 BOM, JLC_CPL.csv placement and orientation documents in this package.
CPL.csv is the native reference; JLC_CPL.csv includes supplier-specific model rotations.

M2_A200T_64MB D2-A1 — PRODUCTION INSTRUCTIONS — 2026-10-27

FILES AND ORDER SETUP
Use M2_A200T_64MB_D2_A1_JLCPCB_FAB.zip as the single fabrication upload. It is
ONE 70 x 80 mm assembly panel containing ONE 46 x 53 mm card. The panel
BOM.csv / CPL.csv and orientation-audit.csv belong to this exact panel.
Do not substitute the separate bare-card reference plots for the panel.
KiCad 10.0.7 native files are included in the separate KICAD archive.
Prepared for JLCPCB upload and quotation; no payment is authorized by this package.
The included impedance workbook must remain inside the Gerber ZIP, as required
by the JLC quote portal. Request production-file confirmation before fabrication.
Do not change spacing, trace widths, stack, MPNs or placements without review.

FABRICATION
Eight layers, nominal finished thickness 0.80 mm, ENIG, green soldermask,
white silkscreen. FIVE assembled first-article cards, one card per panel.
Use the standard nominal 0.8 mm JLC process explicitly requested by the owner.
No special thickness selection is requested. Supplier offered 0.76 +/-0.10 mm;
socket range 0.72..0.88 mm is NOT guaranteed. Incoming neck measurement and
fit inspection are required before insertion; do not force an out-of-range card.
JLC08081H-1080 / NP-155F parameters, outer 1 oz, inner 0.5 oz.
Nominal CAD outer Cu 0.035 mm, inner Cu 0.0152 mm. JLC impedance calculator
uses finished outer Cu 0.04064 mm, mask 0.03048 mm on FR4 /0.01524 mm on Cu.
The required stack order is:
F.Cu signal / In1.Cu GND / In2.Cu signal / In3.Cu FPGA core /
In4.Cu 3V3 + separate HR_1V8 island / In5.Cu signal / In6.Cu GND / B.Cu signal.
Dielectrics top to bottom: 0.0764 mm 1080 pp (Dk3.91), 0.075 core (Dk3.99),
0.1088 mm 2116 pp (Dk4.16), 0.075 core (Dk3.99), 0.1088 mm 2116 pp,
0.075 core, 0.0764 mm 1080 pp. Copper+dielectric sum 0.7566 mm.
Native mask thickness is a nominal visualization allocation, not a
requirement for an exact coating thickness. Preserve the specified stack.

Resin-fill and copper-cap ALL 435 circuit vias (0.20/0.25 mm holes),
including ALL vias touching SMT solder lands, U2 exposed pad and U6 BGA
lands D2/E2. C54/C55 have power and ground vias in their solder lands.
No open via-in-pad holes; produce flat solderable caps.
Tent ordinary vias per supplied mask. The eight 1.10 mm header PTH holes
are NOT filled. The 27 panel NPTH holes are NOT filled. Card:443 total
holes. Panel:470 total holes. No blind/buried/microvias are used.
Minimum track/clearance 0.10/0.10 mm; minimum via 0.40/0.20 mm;
hole-to-copper 0.25 mm; copper-to-profile 0.20 mm. Follow the supplied
mask apertures 1:1. J1 unsoldered contacts have no paste, mask expansion
0.02 mm and minimum mask web 0.10784 mm. Do not cover contact copper.
Use the routed profile, 2 mm gaps, four 5 mm tabs with six mousebites each,
and three 2 mm tooling holes. No V-cut, connector bevel or edge plating.
Retain both-sided 1 mm copper / 3 mm mask fiducials. Perform 100% bare-board
electrical test; supplied IPC-D356 netlist is in electrical-test.ipc.

ASSEMBLY
137 fitted components:135 SMT +2 through-hole headers. No DNP or optional
omissions. Purchase the exact manufacturer part numbers in BOM.csv;
unqualified distributor codes and substitutions are not authorized.
Follow manufacturer moisture handling, baking and lead-free reflow limits.
Support the thin board during both reflow passes; bottom passives first,
top BGA/large parts second. Fit J2/J3 on TOP after SMT reflow. Trim their
solder tails to <=0.6 mm below the PCB without damaging solder joints.
Inspect per IPC-A-610 Class 2. X-ray U1/U6 BGA joints and U2 exposed pad;
check solder bridging, voiding, component polarity and full population.
Use the supplied paste shapes; U2 EP aperture is 1.51 x1.51 mm on a
1.65 x1.65 mm copper pad (83.75% nominal area).

CPL positions are millimetres from the panel lower-left drill/plot origin;
X right, Y up. Both sides use UNMIRRORED XY; rotations are counterclockwise.
J2/J3 coordinates are BODY centroids, not pin-1 anchors. Bottom assembly
SVG/PNG drawings are mirrored for direct underside viewing only; do not
mirror CPL data. Resolve each assembler library's zero rotation using
orientation-audit.csv and actual physical pin-one/polarity, not a package
name or generic 3D model. U1 A1 is card(0.5,35.5). U6 has NO A1 ball:
missing A1 site is card(32,23); A2 ball is card(33,23). C84/C85 positive
stripes face card +X. J2/J3 square pad is pin1. LEDs' marked end is cathode.
Coordinates in this paragraph are native CARD X right / Y down.

After assembly, support the board and cut all four tabs; finish tabs flush
without stressing BGA joints or touching adjacent copper. No tab lies on
the contact edge. Clean and inspect the contacts. Mount with tape as used
for the working FPGA card. There is no FPGA retention screw/hole; the
motherboard ASIC retention post is not part of this mounting scheme.

POWER / FIRST ARTICLE
Use the existing two-wire 3.3 V feed: J2 pin1=3V3, pin2=GND. Do not apply
5 V. J1 uses the custom working C3/D4 pinout, not a standard host pinout;
no card supply net is connected to J1. J3 is 3.3 V JTAG (1=3V3 sense,
2=GND,3=TCK,4=TMS,5=TDI,6=TDO). Do not back-power through the programmer.
First bench startup: current-limited 3.3 V, check for shorts and polarity,
then verify 1.0 V core /1.8 V AUX /separate 1.8 V memory, power-good and
PROGRAM_B timing before configuration. Scope ripple/startup/load steps;
verify flash/JTAG, all motherboard signals and temperatures under load.
C3 has a shared 2 A 3.3 V regulator and shared 1.1 A 5 V PTC input budget.
The card's 6 A-rated core converter does NOT increase motherboard power.
Validate the intended bitstream's power and cooling within that budget.
Check final underside clearance/header-tail clearance in the real socket.

U6 S80KS5122GABHI020 is 512 Mbit=64 MiB. Initialize BOTH 256 Mbit dies and
split bursts at the 32 MiB boundary; test the entire 64 MiB including that
boundary. Begin HyperRAM bring-up at 50 MHz. Supplied XDC is a checked
board pin/bank map, not a completed controller/PHY implementation or timing
closure. Adapt the FPGA design and PHY/constraints to XC7A200T; an A100T
bitstream cannot be reused. No functional bitstream is included. U5 is
128 Mbit configuration flash; A200T configuration is 77,845,216 bits.
Infineon model verification:355 checks/101 transactions passed with documented
model corrections, including both dies and masked writes. Implemented A200T
50 MHz I/O timing probe passed setup/hold and DRC. These are NOT a complete
application-controller bitstream or hardware test;200 MHz is not qualified. Manufacture as first articles, then record these bench
results before committing to volume production.
'''
(R/'manufacturing/MANUFACTURING_NOTES.txt').write_text(notes)
audit=f'''M2_A200T_64MB D2-A1 — RELEASE AUDIT — 2026-10-27

Manufacturing release gate: PASS. Hardware tested: NO. Order submitted: NO.
This is a completed routed first-article design, with the bench and firmware
limits listed in MANUFACTURING_NOTES.txt; it is not a volume hardware qualification.

Native KiCad 10.0.7: card and panel DRC have zero reported errors/warnings/
exclusions and zero unconnected items after final full zone refill and
all-track-errors checks. Card schematic parity: zero findings. ERC: zero
reported findings across 37 sheets. Exact ignored check keys are retained
in release-gate.json (library/filter/courtyard/centering/tuning metadata;
ERC label/junction/SPICE/filter metadata). No individual DRC exclusions.
Electrical clearance, short, hole, width, mask-bridge and connection rules
remain enabled as errors; rule values are in the native projects.

Package audit: 140 physical circuit/contact/test footprints, zero failures.
Every new/custom/retained custom footprint is reconstructed numerically
from actual visually inspected manufacturer drawings. footprint-audit.json
records exact MPN, package/drawing revision, dimensional classification,
tolerances, pad sizes/centres, terminal overlap, mask/paste, pin numbering
and orientation for every reference. The Coilcraft XAL5030 pad centres
are +/-1.655 mm (3.31 centre pitch), not an outside-span interpretation.
Header holes are 1.10 mm: with +0.13/-0.08 mm process tolerance the minimum
is 1.02 mm, matching Samtec's recommended 1.02 mm finished hole. Square
post 0.64 mm is a manufacturer REFERENCE dimension, not an invented limit.

Independent Gerbonara 1.6.3 output checks, separate from KiCad DRC:
- Every Cu/mask/paste component/contact aperture: 2,573 per card AND panel.
- Every routed segment: 7,658 per card AND panel.
- Every via layer flash: 3,480 per card AND panel.
- Eight filled-zone layer-area comparisons per board.
- Card 443 holes /18 profile elements; panel470 holes /175 profile elements.
- All 12 panel fiducial copper/mask apertures, no fiducial paste.
- Excellon coordinate grid1 um; maximum coordinate quantization0.5 um.
All output audits:zero errors; each checked file is SHA256 bound.

Integration audit:67 working D4 contact copper/net maps,11 D4 key-profile
elements,879 rigid panel pad transforms,199 FPGA power/dedicated pins,
17 TPS54618 physical pin functions,274 assembly centroid/side/rotation
checks and1,756 IPC-D356 component-pad positions/nets pass. Three D4 and
three C3 preservation hashes match. Each of137 components is present in
both BOM/CPL sets with exact MPN. Original A100T D4 and C3 files unchanged.
Connector copper/net/key is exact D4; contact MASK expansion deliberately
changed from0.05 to0.02 mm to obtain >=0.10 mm mask webs. This is not a
claim that the whole soldermask is identical to the original board.

Vivado 2026.1 independent FBG484 pin plan:58 signals; BIVC-1,NSTD-1,UCIO-1
zero violations. HR bank13 LVCMOS18; motherboard I/O LVCMOS33. RWDS is on
W11 MRCC. DRIVE8 and slew are explicit on outputs AND bidirectional pins.
Unused GTP pins follow UG482 v1.9 Table5-4:analog supplies/RREF/RX grounded,
TX and REFCLK pins floating. Pin check is not implemented-user-design STA.

Signal routing uses all measured memory segments/vias with no branch tails.
Estimated electrical-equivalent length mismatch:worst DQ/RWDS
{metrics['max_DQ_to_RWDS_equivalent_outer_mm']:.6f} mm; DQ spread {metrics['DQ_range_equivalent_outer_mm']:.6f} mm;
clock pair {clock:.6f} mm. Method includes layer dielectric and actual
traversed via depth; excludes package/internal buffer/receiver effects,
series-resistor RC and full signal integrity/implemented PHY timing.
JLC calculator outer50 ohm SE width0.1072 mm; outer100 ohm differential
width0.1021 mm/gap0.35 mm. All memory signals use outer signal layers.
Actual filled reference planes were screened: all gaps are identified via/PTH
antipads; every memory signal transition has ground stitching within1.894 mm.
Short pad launches are excluded from uniform-line coupon requirements.
Independent 2D section estimates corroborate the requested impedance range;
no full-board analog SI or hardware TDR is claimed. Initial bring-up is50 MHz;
200 MHz is not a qualified operating point.

Power analytical review:1.007539 V nominal core; setpoint corner range
0.99336..1.02188 V, approximately497.2 kHz. Two680 uF low-ESR polymer
capacitors provide1360 uF nominal/1088 uF minimum. Independent compensation
estimate minimum phase margin80.84 degrees; this is not measured stability.
Input bulk114.1 uF nominal locally. Power-good RC delays PROGRAM_B nominally
about50 ms; sequencing/startup must be scoped. Core converter package,
VIN/FB physical pins, EP/via thermal return, bootstrap and compensation
are explicitly checked. C3 shared power limits remain binding.

Visual review completed:actual final populated native render, all eight
copper layers rendered independently from final Gerbers, and top/bottom
assembly drawings. 3D bodies are nominal models, not footprint evidence.
The final circuit is46x53 mm with original22 mm mating neck, within the
user's permitted expansion; tape mount, no ASIC retention hole. Temporary
one-up assembly panel70x80 mm is removed after assembly.

Machine-readable evidence:release-gate.json, footprint-audit.json,
footprint-evidence-index.json, integration-audit.json, final-routing-metrics.json,
land-aperture-audit.json and fabrication-audit.json for both board outputs.
Archives exclude trial PCBs and historical routing/tuning mutation scripts.
Any geometry/component/stack change invalidates this gate and requires
fresh refill, native/ERC/parity checks and both independent Gerber audits.
'''
(R/'manufacturing/RELEASE_AUDIT.txt').write_text(audit)
(R/'README.txt').write_text('''M2_A200T_64MB D2-A1 — 2026-10-27
Open jmr_a200t_hyperram_d2.kicad_pro in KiCad10.0.7. All37 schematic pages,
custom footprints/symbols and137 nominal component models are included.
Native project is authoritative. Historical tuning scripts are not release inputs.

Manufacture using manufacturing/M2_A200T_64MB_D2_A1_PRODUCTION_PACKAGE.zip.
Read MANUFACTURING_NOTES.txt before ordering; use its ONE panel FAB ZIP and
matching panel BOM/CPL. Separate card output is reference only.
46x53mm card,8 layers,0.8mm nominal; A200T/64MiB,external3.3V,tape mount.
D4 contact copper/key/pinout and original motherboard preserved.

Manufacturing gate passed; no order submitted. Hardware remains untested.
First-article power,thermal,memory,motherboard-fit and firmware tests are
required. New FPGA bitstream/HyperRAM PHY implementation and complete STA
are outside this PCB package. Start memory at50MHz. See RELEASE_AUDIT.txt.

Audit scripts require pcbnew10.0.7 and Gerbonara1.6.3 for independent output
parsing. Integration report also covers unchanged baseline files outside
this archive. Individual evidence reports preserve original absolute paths
for provenance; manifests use portable archive-relative names.
''')
# Flat FAB upload plus the impedance workbook explicitly requested by JLC portal.
g=R/'manufacturing/panel/gerbers';fab=R/'manufacturing/M2_A200T_64MB_D2_A1_JLCPCB_FAB.zip'
fabfiles=sorted(p for p in g.iterdir() if p.suffix in {'.gtl','.gbl','.g1','.g2','.g3','.g4','.g5','.g6','.gts','.gbs','.gtp','.gbp','.gto','.gbo','.gm1','.gbrjob','.drl'})
assert len(fabfiles)==18,[p.name for p in fabfiles]
impedance=R/'manufacturing/M2_A200T_64MB_D2_A1_IMPEDANCE.xlsx'
assert impedance.is_file()
fabfiles.append(impedance)
with zipfile.ZipFile(fab,'w',zipfile.ZIP_DEFLATED) as z:
 for p in fabfiles:z.write(p,p.name)
def zip_manifest(out,files):
 files=dict(sorted(files.items()));manifest=''.join(sha(p)+'  '+name+'\n' for name,p in files.items())
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for name,p in files.items():z.write(p,name)
  z.writestr('SHA256SUMS.txt',manifest)
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None
  for name,p in files.items():assert hashlib.sha256(z.read(name)).hexdigest()==sha(p)
 return {'sha256':sha(out),'files':len(files)+1,'bytes':out.stat().st_size}
prod={fab.name:fab,'MANUFACTURING_NOTES.txt':R/'manufacturing/MANUFACTURING_NOTES.txt','RELEASE_AUDIT.txt':R/'manufacturing/RELEASE_AUDIT.txt','release_status.json':R/'release_status.json'}
for p in (R/'manufacturing/panel/assembly').iterdir():
 if p.suffix in ['.csv','.svg','.png','.pdf','.txt']:prod['assembly/'+p.name]=p
prod[impedance.name]=impedance
for p in [g/'electrical-test.ipc',g/'drill-report.txt',*sorted(g.glob('*drl_map.svg'))]:
 assert p.exists(),p
 prod['test-and-drill/'+p.name]=p
for rel in evidence+['review/footprint-evidence-index.json','review/final-routing-metrics.json','review/release-gate.json','review/core-power-analysis.json','review/stackup.json','review/connector-mask-review.json','review/unused-transceiver-review.json','review/d2-physical-routing-audit.json','review/d2-manufacturing-process.json','review/return-path-audit.json','review/impedance-section-review.json','review/ram50-verification.json','review/a200t-io50-verification.json','review/field-solver-parallel-plate-validation.json','review/visual-qa.json']:
 prod['audit/'+rel]=R/rel
for name in drawingfiles:prod['audit/drawings/'+name]=R/'evidence'/name
production=R/'manufacturing/M2_A200T_64MB_D2_A1_PRODUCTION_PACKAGE.zip';productioninfo=zip_manifest(production,prod)
native={'manufacturing/'+production.name:production,'manufacturing/MANUFACTURING_NOTES.txt':R/'manufacturing/MANUFACTURING_NOTES.txt','manufacturing/RELEASE_AUDIT.txt':R/'manufacturing/RELEASE_AUDIT.txt'}
for p in R.glob('*.kicad_*'):
 if p.suffix=='.kicad_sch' or p.name in ['jmr_a200t_hyperram_d2.kicad_pcb','jmr_a200t_hyperram_d2.kicad_pro']:native[p.name]=p
for name in ['fp-lib-table','sym-lib-table','a200t_hyperram_pins.xdc','README.txt','release_status.json']:native[name]=R/name
for p in (R/'library').rglob('*'):
 if p.is_file():native[str(p.relative_to(R))]=p
for rel in ['source/components.json','source/io_plan.json','source/fpga_package_pins.json','source/check_io.py','source/check_io.tcl','source/audit_footprints.py','source/audit_gerber_lands.py','source/audit_fabrication.py','source/extract_fab_geometry.py','source/measure_hyperbus.py','source/review_core_power.py','source/export_manufacturing.py','source/export_assembly_views.py','source/build_assembly_panel.py','source/prepare_release.py','evidence/vivado-package-pins.csv','review/io-plan.csv','renders/M2_A200T_64MB_D2_POPULATED.png']:
 native[rel]=R/rel
for name,p in prod.items():
 if not name.endswith('.zip'):native['manufacturing/release/'+name]=p
for p in (R/'manufacturing/panel').rglob('*'):
 if p.is_file() and (p.suffix in ['.kicad_pcb','.kicad_pro','.kicad_mod'] or p.name in ['fp-lib-table','panel-transform.json']):native[str(p.relative_to(R))]=p
# Keep verification inputs and reports at original paths as well.
for name,p in prod.items():
 if name.startswith('audit/') and not name.startswith('audit/drawings/'):native[name[6:]]=p
for name in drawingfiles:native['evidence/'+name]=R/'evidence'/name
nativezip=R/'M2_A200T_64MB_D2_A1_KICAD.zip';nativeinfo=zip_manifest(nativezip,native)
archives={str(p.relative_to(R)):info for p,info in [(fab,{'sha256':sha(fab),'files':len(fabfiles),'bytes':fab.stat().st_size}),(production,productioninfo),(nativezip,nativeinfo)]}
write('manufacturing/archive-checksums.json',archives)
(R/'manufacturing/ARCHIVE_SHA256SUMS.txt').write_text(''.join(info['sha256']+'  '+name+'\n' for name,info in archives.items()))
print(json.dumps({'release_gate':'PASS','archives':archives},indent=2))
