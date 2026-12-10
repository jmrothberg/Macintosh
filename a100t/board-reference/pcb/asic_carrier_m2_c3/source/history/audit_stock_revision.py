from pathlib import Path
import pcbnew as p,json,hashlib,shutil
r=Path(__file__).resolve().parents[1];oldpath=r/'review/before-stock-revision/jmr_carrier_c2.kicad_pcb';newpath=r/'jmr_carrier_c2.kicad_pcb';old=p.LoadBoard(str(oldpath));new=p.LoadBoard(str(newpath));fs={f.GetReference():f for f in new.GetFootprints()};subs=json.loads((r/'source/stock_substitutions.json').read_text())['parts']
def nets(f):return {p.GetNumber():p.GetNetname() for p in f.Pads() if p.GetNumber()}
for f in old.GetFootprints():
 n=fs[f.GetReference()]
 if f.GetReference()!='U11':assert nets(f)==nets(n),f.GetReference();assert f.GetPosition()==n.GetPosition() and f.GetOrientationDegrees()==n.GetOrientationDegrees(),f.GetReference()
 if f.GetReference() not in subs:assert f.GetFPID()==n.GetFPID(),f.GetReference()
assert nets(fs['U11'])=={'1':'GND','2':'V5','3':'ISO_5V','5':'ISO_GND','6':'','7':''}
assert len(list(old.GetFootprints())) + 1 == len(fs)
assert nets(fs['LOGO1']) == {}
def tracks(b):
 return {t.m_Uuid.AsString():(t.GetNetname(),t.GetLayer(),t.GetStart().x,t.GetStart().y,t.GetEnd().x,t.GetEnd().y,t.GetWidth(p.F_Cu) if isinstance(t,p.PCB_VIA) else t.GetWidth()) for t in b.GetTracks()}
a=tracks(old);z=tracks(new);changed=[v for k,v in a.items() if z.get(k)!=v];allowed={'CLK_OSC','V5','GND','ISO_5V','ISO_GND'};assert all(x[0] in allowed for x in changed),changed
for k,v in z.items():
 if k not in a:assert v[0] in allowed,v
texts={t.m_Uuid.AsString():(t.GetText(),t.GetPosition()) for t in new.GetDrawings() if isinstance(t,p.PCB_TEXT)}
for t in old.GetDrawings():
 if isinstance(t,p.PCB_TEXT):assert texts[t.m_Uuid.AsString()]==(t.GetText(),t.GetPosition())
# Full-board via/SMT overlap inventory for POFV process.
vip=[]
for t in new.GetTracks():
 if not isinstance(t,p.PCB_VIA):continue
 for f in fs.values():
  for pad in f.Pads():
   if pad.GetAttribute()==p.PAD_ATTRIB_SMD and pad.IsOnLayer(p.F_Cu) and pad.GetEffectiveShape(p.F_Cu).Collide(t.GetEffectiveShape(p.F_Cu),0):vip.append({'ref':f.GetReference(),'pin':pad.GetNumber(),'net':pad.GetNetname(),'x_mm':p.ToMM(t.GetPosition().x),'y_mm':p.ToMM(t.GetPosition().y)})
for fn in ['keyboard_usb.sv','keyboard_usb.lpf']:
 with __import__('zipfile').ZipFile(r/'review/before-status-leds/JMR_C2_JLCPCB_REVIEW.zip') as zz:assert zz.read('programming/'+fn)==(r/'programming'/fn).read_bytes()
report={'board_sha256':hashlib.sha256(newpath.read_bytes()).hexdigest(),'baseline_sha256':hashlib.sha256(oldpath.read_bytes()).hexdigest(),'changed_part_positions':len(subs),'all_other_pin_nets_and_placements_preserved':True,'U11_functional_rails_preserved_with_new_pin_numbers':True,'M2_ASIC_connector_unchanged':True,'all_board_text_and_branding_preserved':True,'added_padless_front_silkscreen_footprint':'LOGO1','all_six_LED_pin_nets_preserved':True,'modified_existing_track_count':len(changed),'modified_track_nets':sorted(set(x[0] for x in changed)),'keyboard_RTL_and_constraints_unchanged':True,'keyboard_target':'LCMXO2-1200HC-4SG32I','keyboard_sha256':hashlib.sha256((r/'programming/keyboard_usb.bit').read_bytes()).hexdigest(),'vias_overlapping_SMD_pads_require_filled_capped':vip,'physical_operation_tested':False,'manufacturing_release':False}
(r/'review/stock-revision-audit.json').write_text(json.dumps(report,indent=2)+'\n')
print('Stock revision preservation PASS; overlaps',sorted(set((x['ref'],x['pin']) for x in vip)))
