"""Audit LED pins/currents and preservation against the pre-change routed PCB."""
from pathlib import Path
import sys,json,hashlib,zipfile
import pcbnew as p
R=Path(__file__).resolve().parents[1];path=Path(sys.argv[1]) if len(sys.argv)>1 else R/'jmr_carrier_c2.kicad_pcb'
b=p.LoadBoard(str(path));old=p.LoadBoard(str(R/'review/before-status-leds/jmr_carrier_c2.kicad_pcb'))
f={a.GetReference():a for a in b.GetFootprints()}
actual=lambda ref:{q.GetNumber():q.GetNetname() for q in f[ref].Pads() if q.GetNumber()}
expected={'U24':{'1':'','2':'RESET_N','3':'GND','4':'RESET_LED_N','5':'VDD_IO'},'U27':{'1':'','2':'RAILS_GOOD','3':'GND','4':'RAILS_LED_H','5':'VDD_IO'},'U25':{'1':'RAILS_GOOD','2':'GND','3':'VDD_IO','4':'','5':'CORE_LED_SENSE','6':'VDD_IO'},'U26':{'1':'RAILS_GOOD','2':'GND','3':'VDD_IO','4':'','5':'VDD_IO','6':'VDD_IO'},'D9':{'1':'GND','2':'POWER_LED_A'},'D10':{'1':'GND','2':'RAILS_LED_A'},'D11':{'1':'RESET_LED_N','2':'RESET_LED_A'},'R92':{'1':'V5','2':'POWER_LED_A'},'R93':{'1':'RAILS_LED_H','2':'RAILS_LED_A'},'R94':{'1':'VDD_IO','2':'RESET_LED_A'},'R95':{'1':'VDD_IO','2':'RAILS_GOOD'},'R96':{'1':'VDD_CORE','2':'CORE_LED_SENSE'},'R97':{'1':'CORE_LED_SENSE','2':'GND'}}
for ref,pins in expected.items():assert actual(ref)==pins,(ref,actual(ref),pins)
for ref in ['C95','C96','C97','C98']:assert actual(ref)=={'1':'VDD_IO','2':'GND'}
for of in old.GetFootprints():
 ref=of.GetReference();nf=f[ref];assert of.GetPosition()==nf.GetPosition() and of.GetOrientationDegrees()==nf.GetOrientationDegrees(),ref
 assert {q.GetNumber():q.GetNetname() for q in of.Pads() if q.GetNumber()}==actual(ref),ref
 oldid=of.GetFPID();newid=nf.GetFPID();assert (oldid.GetLibNickname(),oldid.GetLibItemName())==(newid.GetLibNickname(),newid.GetLibItemName()),ref

def track(t):
 via=isinstance(t,p.PCB_VIA)
 return [t.GetNetname(),t.GetLayer(),t.GetStart().x,t.GetStart().y,t.GetEnd().x,t.GetEnd().y,t.GetWidth(p.F_Cu) if via else t.GetWidth(),t.GetDrillValue() if via else None]
newtracks={t.m_Uuid.AsString():track(t) for t in b.GetTracks()}
for t in old.GetTracks():assert newtracks[t.m_Uuid.AsString()]==track(t),t.m_Uuid.AsString()
newtext={t.m_Uuid.AsString():t for t in b.GetDrawings() if isinstance(t,p.PCB_TEXT)}
for t in old.GetDrawings():
 if isinstance(t,p.PCB_TEXT):
  n=newtext[t.m_Uuid.AsString()];assert t.GetText()==n.GetText() and t.GetPosition()==n.GetPosition() and t.GetLayer()==n.GetLayer(),t.GetText()
# Conservative shorted-LED currents bound actual LED current without relying on typical Vf.
power_max=5.5/(2150*.99);status_max=3.6/(1000*.99)
core_threshold=.405*(1+100000/31600)
report={'board':str(path),'new_parts':17,'legacy_footprints_preserved':len(list(old.GetFootprints())),'legacy_tracks_vias_preserved':len(list(old.GetTracks())),'pin_and_led_polarity_checks':'PASS','power_led_max_short_current_mA':power_max*1000,'status_led_max_short_current_mA':status_max*1000,'max_resistor_dissipation_mW':max(5.5*power_max,3.6*status_max)*1000,'buffer_drive_rating_at_3V_mA':24,'added_RESET_N_input_leakage_max_uA':5,'added_reset_pullup_drop_bound_V':5e-6*10000,'rail_good_pullup_high_drop_bound_V':(5e-6+2*.3e-6)*10000,'core_status_nominal_falling_threshold_V':core_threshold,'io_status_nominal_falling_threshold_V':3.07,'rail_status_release_delay_nominal_ms':20,'original_sense_network_loaded_by_new_monitor':False,'original_reset_logic_and_timing_modified':False,'buffer_Ioff_max_uA':10,'physical_tests_performed':False}
assert power_max<.003 and status_max<.004 and report['max_resistor_dissipation_mW']<20
oldids={t.m_Uuid.AsString() for t in old.GetTracks()};vip=[]
for via in b.GetTracks():
 if not isinstance(via,p.PCB_VIA) or via.m_Uuid.AsString() in oldids:continue
 for fp in b.GetFootprints():
  for pad in fp.Pads():
   if pad.GetAttribute()==p.PAD_ATTRIB_SMD and pad.GetNetname()==via.GetNetname() and pad.GetEffectiveShape(p.F_Cu).Collide(via.GetEffectiveShape(p.F_Cu),0):vip.append({'ref':fp.GetReference(),'pin':pad.GetNumber(),'x_mm':p.ToMM(via.GetPosition().x),'y_mm':p.ToMM(via.GetPosition().y)})
report['new_vias_overlapping_SMD_pads_require_filled_capped']=vip
report['board_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
report['baseline_board_sha256']=hashlib.sha256((R/'review/before-status-leds/jmr_carrier_c2.kicad_pcb').read_bytes()).hexdigest()
with zipfile.ZipFile(R/'review/before-status-leds/JMR_C2_JLCPCB_REVIEW.zip') as z:
 for name in ['keyboard_usb.bit','keyboard_usb.sv','keyboard_usb.lpf']:
  assert z.read('programming/'+name)==(R/'programming'/name).read_bytes(),name
report['keyboard_programming_image_and_logic_unchanged']=True
(R/'review/status-led-audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
