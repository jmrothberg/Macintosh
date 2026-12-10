"""Connection/tolerance audit, not an analog simulation or silicon qualification."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[1];root=R.parents[1]
cs={c['ref']:c for c in json.loads((R/'source/selected-parts.json').read_text())}
for ref in ['U6','U25']:assert cs[ref]['mpn']=='TPS3808G18DBVR'
for ref in ['R8','R96']:assert cs[ref]['value']=='0'
assert cs['R97']['dnp']
assert not cs['R9']['dnp'] and cs['R9']['value']=='1.5k'
assert cs['U2']['mpn']=='TLV76118DCYR'
assert cs['D12']['pins']=={'1':'VDD_IO','2':'VCORE_REG'}
assert cs['U6']['pins']['1']==cs['U7']['pins']['1']=='RESET_ALL_N'
assert cs['U6']['pins']['6']==cs['U7']['pins']['6']=='VDD_IO'
assert cs['U6']['pins']['5']=='CORE_SENSE'
assert cs['U7']['pins']['5']=='VDD_IO'
assert cs['U6']['pins']['3']==cs['U7']['pins']['3']=='RESET_BUTTON_N'
assert cs['R8']['pins']=={'1':'VDD_CORE','2':'CORE_SENSE'}
assert cs['U25']['pins']['1']==cs['U26']['pins']['1']=='RAILS_GOOD'
rtl=root/'asic/jmr/chip/25mhz/jmr_openframe_chip_top.v';s=rtl.read_text()
assert 'wire rst_pad = resetb_l & ~por_l & gpio_in[1];' in s
assert "if (!rst_pad)         rst_cnt <= 7'd0;" in s
assert 'else if (!rst_cnt[6]) rst_cnt <= rst_cnt +' in s
assert 'always @(posedge clk_core or negedge rst_pad)' in s
assert 'else          rst_n_q <= rst_cnt[6];' in s
# TI SBVS050N: fixed VIT <=3.3V +/-1.5% over full temperature,
# maximum fixed-version hysteresis 2.5%. Use full-temperature bounds.
rows=[]
for name,nom,threshold,min_reg in [('core',1.8,1.67,1.8*.9825),('io',3.3,3.07,3.3*.98)]:
 low=threshold*.985;high=threshold*1.015*1.025
 assert high<min_reg
 rows.append(dict(rail=name,nominal_V=nom,minimum_regulator_V=min_reg,lowest_falling_threshold_V=low,highest_rising_threshold_V=high,DC_startup_margin_V=min_reg-high))
old_max=.405*1.02*(1+101000/31284)*1.03+25e-9*101000
assert old_max>1.8*.98
out={'check':'PASS_STATIC_THRESHOLD_BUDGET','scope':'Manufacturer full-temperature/load DC accuracy for core regulator, supervisor thresholds and RTL reset structure; not whole-board transient qualification','regulator':'TLV76118DCYR','datasheets':['TI TLV761 SBVS349D section 5.5','TI TPS3808 SBVS050N sections 4 and 6.5'],'corrected_fixed_thresholds':rows,'external_reset_nominal_delay_ms':47,'minimum_load_mA':1.8*.9825/1515*1000,'reverse_bypass':'D12 PMEG2010ER,115 cathode to VDD_IO, anode to VCORE_REG, per TI Fig 7-1','asic_rtl_sha256':hashlib.sha256(rtl.read_bytes()).hexdigest(),'hardware_tested':False,'note':'Core accuracy includes 1mA-1A load and -40 to 125C junction temperature with input >=3V; this is not an assertion that PCB thermal design supports 1A. IO comparison uses regulator 2% bound. Nominal CT delay is not a guaranteed minimum. No complete-board analog transient or ASIC pad-power model is available.'}
out['core_interconnect_sensitivity']=[{'assumed_total_series_ohm':res,'core_load_A':amps,'margin_V':rows[0]['DC_startup_margin_V']-res*amps} for res in [.05,.1] for amps in [.15,.3]]
out['interconnect_note']='Sensitivity assumptions, not extracted PCB resistance or a guaranteed current envelope; includes R3 link and copper after the LDO. Minimum load resistor adds about 1.2mA.'
(R/'review/startup-audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
