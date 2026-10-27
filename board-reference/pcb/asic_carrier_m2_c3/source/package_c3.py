"""Package one consistent C3 review set; never submits or changes an order."""
from pathlib import Path
import zipfile,hashlib,json,csv,datetime
R=Path(__file__).resolve().parents[1];M=R/'manufacturing';sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
drc=json.loads((R/'review/drc.json').read_text());erc=json.loads((R/'review/erc.json').read_text())
assert not drc['violations'] and not drc['unconnected_items'] and not drc.get('schematic_parity')
assert not any(s['violations'] for s in erc['sheets'])
assert not json.loads((R/'review/netlist-audit.json').read_text())['mismatches']
assert not json.loads((R/'review/interface-preservation.json').read_text())['changes_to_pad_map_position_size_drill']
parts=json.loads((R/'source/selected-parts.json').read_text());expected={c['ref'] for c in parts if c['kind']!='testpoint' and not c.get('dnp')}
cpl=list(csv.DictReader((M/'assembly/CPL.csv').open()));assert {c['Designator'] for c in cpl}==expected and len(cpl)==len(expected)==227
bom=list(csv.DictReader((M/'assembly/BOM.csv').open()));assert set(','.join(c['Designator'] for c in bom).split(','))==expected
assert all(int(c['Installed quantity for 5'])==int(c['Quantity per board'])*5 for c in bom)
assert sha(R/'programming/keyboard_usb.bit')=='7bdfb9fce8d95090ac246eb93a2ecfdc4319d7fce0baccb3d19528c0adbad3c2'
checks={'completed_on':'2026-09-09','KiCad':drc['kicad_version'],'DRC_violations':0,'unconnected':0,'ERC_violations':0,'schematic_sheets':len(erc['sheets']),'schematic_PCB_mismatches':0,'C2_ASIC_connector_geometry_preserved':True,'assembled_boards':5,'fitted_positions_per_board':227,'BOM_groups':len(bom),'mock_programmer_tests':5,'keyboard_protocol_simulation':'PASS 38 bytes','core_clock_simulation':'PASS all four modes','hardware_tested':False,'order_updated':False,'status':'ORDER_HOLD_CARD_CONTRACT_AND_FACTORY_ACCEPTANCE','open_qualification':['Final ASIC/package/M.2 card contract: reference card pad19 NC versus repository VSSIO/GND.','JLCPCB stackup/USB impedance, filled/capped vias, exact parts and placement acceptance.','First-article startup, full load/temperature margin, brownout, shutdown/back-power, USB programming and all peripheral operation.']}
(R/'review/release-summary.json').write_text(json.dumps(checks,indent=2)+'\n')
keyfiles=[R/'jmr_carrier_c3.kicad_pcb',R/'jmr_carrier_c3.kicad_pro',R/'jmr_carrier_c3.kicad_sch',M/'assembly/BOM.csv',M/'assembly/CPL.csv',R/'programming/keyboard_usb.bit']
text='''# C3 CAD completion and release checks

2026-09-09 — **routed CAD complete; power correction checked; final card contract and factory sourcing/process acceptance pending. Not submitted or physically qualified.**

## Completed checks

- Native KiCad 9.0.8 DRC: **0 violations, 0 unrouted connections**; no DRC exclusions.
- Schematic ERC: **0 violations across 15 sheets**.
- Independent schematic-netlist versus PCB-pad audit: **0 mismatches**.
- All 69 M.2 socket contacts checked against the saved reference-card mapping. C2 socket, retention, connector, switch and jumper pad geometry/net maps preserved; C2 CAD checksum unchanged.
- Independent manufacturer pin-table checks for 18 critical parts, including FT2232H, programming buffers, rail supervisors and U11.
- BOM/CPL set equality: **227 fitted positions, 76 BOM groups, five boards**. R97 excluded; R9 1.5k and D12 fitted. U2 requires global sourcing confirmation. Exact catalog identifiers retained; stock is not reserved.
- Additional reset stress simulation: **938 recoveries pass** across four speeds, three reset sources, edge offsets, chatter and missing clock. Formal safety proof and four release covers also pass. See `simulation/README.md` for assumptions, historical failures and model limitations.
- Core-clock simulation passes all four modes, UART divisors, pulse integrity, reset-time selection and live-select immunity.
- Keyboard protocol simulation passes 38 output bytes covering modifiers, control keys, BASIC input, repeat/release, framing timeout, unplug/replug and reset.
- Five programmer failure-handling tests pass using mocked USB/JTAG responses. The CPLD image hash is checked before programming.
- Native schematic, assembly and four-layer PDFs rendered and visually reviewed. Top and angled 3D views inspected; speed-shunt graphics corrected to match wiring. Some 3D bodies are simplified.

## Before fabrication approval / hardware qualification

1. Reconcile the final ASIC/package/M.2 card contract: QFN pad 19 is NC on the reference card but VSSIO/GND in the repository CSV. The carrier preserves the reviewed reference mapping; it cannot establish an unseen card's correctness.
2. Obtain JLCPCB acceptance of the stackup and 90-ohm USB pair, filled/capped via-in-pad process, exact MPNs and polarized/connector placements. Native DRC is not an impedance calculation or assembly DFM approval.
3. Confirm U2 TLV76118DCYR sourcing; no LCSC code or approved substitute is supplied. The former regulator/reset margin issue was corrected with U2, fitted R9 and D12 reverse bypass. The updated regulator's minimum specified output is 1.7685V, compared with maximum reset release 1.737426V: 31.07mV before interconnect loss. This static check does not qualify whole-board transients, ASIC analog pad power, actual current or PCB thermal behavior. No personal measurement task is assigned to the owner.

Additional evidence: 6,912 VGA DAC points are monotonic; USB field-solver nominal result is 86.1–86.8 ohms, with individual modeled sensitivities 80.4–93.5 ohms. These do not replace actual factory impedance acceptance or establish a working assembled computer. Historical candidate SPICE runs are explicitly unvalidated and are not used to approve the board.

The existing five-board C2 order SMT026090763236 has **not** been changed. The user now plans to request cancellation and use a new C3 order. No cancellation or new order was performed. The new-order assembly note is a draft only. FPGA and HDMI support are future work.

## Authoritative file hashes (SHA-256)

'''
for f in keyfiles:text+=f'- `{f.relative_to(R)}`: `{sha(f)}`\n'
(R/'review/RELEASE_CHECKS.md').write_text(text)
with zipfile.ZipFile(M/'JMR_C3_GERBERS.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in sorted((M/'gerbers').iterdir()):
  if f.suffix.lower() not in ['.pdf','.rpt']:z.write(f,f.name)
files=[]
for f in R.iterdir():
 if f.is_file() and (f.suffix in ['.kicad_pcb','.kicad_pro','.kicad_sch'] or f.name in ['README.md','fp-lib-table','sym-lib-table']):files.append(f)
for folder in ['library','docs','manufacturing/assembly','manufacturing/gerbers','review/final-views','simulation']:
 files.extend(f for f in (R/folder).rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.suffix != '.vvp')
files += [R/'sources'/name for name in ['FTDI-FT2232H.pdf','TI-TPS3808.pdf','TRACO-TRN1SM.pdf','TE-2199230-4.pdf','Wurth-9774030243R.pdf','Lattice-MachXO2.pdf','CH9350DS.pdf','TI-TLV761.pdf']]
files += [M/'FABRICATION.md',M/'JMR_C3_GERBERS.zip',R/'source/selected-parts.json']
for name in ['RELEASE_CHECKS.md','release-summary.json','drc.json','erc.json','netlist.xml','netlist-audit.json','manufacturer-pin-audit.json','electrical-map-audit.json','interface-preservation.json','startup-audit.json','model-path-audit.json','routing-metrics.json','clock-simulation.log','keyboard-simulation.log','programmer-tests.log','power-order-gate.json','c2-c3-retention-audit.json','parity-metadata-normalization.json']:
 files.append(R/'review'/name)
for name in ['README.md','JLCPCB_PROGRAMMING_TEST.md','program_keyboard.py','test_program_keyboard.py','keyboard_usb.bit','keyboard_usb.sv','keyboard_usb.lpf','tb_keyboard_usb.sv','build_usb.sh','SHA256SUMS_USB','usb-timing.json','usb-place-route.log']:
 files.append(R/'programming'/name)
files=sorted(set(files));manifest=''.join(f'{sha(f)}  {f.relative_to(R)}\n' for f in files)
with zipfile.ZipFile(M/'JMR_C3_JLCPCB_REVIEW.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in files:z.write(f,str(f.relative_to(R)))
 z.writestr('MANIFEST_SHA256.txt',manifest)
(M/'SHA256SUMS.txt').write_text(''.join(f'{sha(f)}  {f.relative_to(R)}\n' for f in [M/'JMR_C3_JLCPCB_REVIEW.zip',M/'JMR_C3_GERBERS.zip',*keyfiles]))
with zipfile.ZipFile(M/'JMR_C3_JLCPCB_REVIEW.zip') as z:
 assert z.testzip() is None
 for row in z.read('MANIFEST_SHA256.txt').decode().splitlines():
  digest,name=row.split('  ',1);assert hashlib.sha256(z.read(name)).hexdigest()==digest,name
print('Verified',len(files),'files in review ZIP;',len(expected),'assembly positions; all archived checksums match.')
print(M/'JMR_C3_JLCPCB_REVIEW.zip')
