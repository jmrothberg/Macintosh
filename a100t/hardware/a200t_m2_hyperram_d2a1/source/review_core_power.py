"""TI datasheet small-signal model and explicit component-tolerance sweep.
This is a design calculation; bench load-step/ripple/thermal tests remain.
"""
from pathlib import Path
import numpy as np,json,itertools
R=Path(__file__).resolve().parents[1]
fs=171032/(402**.974)*1000
f=np.geomspace(1,fs/2,20000);s=2j*np.pi*f
corners=[]
for load,C,esr,rt,ct,cp in itertools.product([.34,1,2,4,6],[.00110,.00140,.00175],[.0015,.003,.006],[.99,1.01],[.9,1.1],[.95,1.05]):
 rr=9090*rt;cz=100e-9*ct;ch=470e-12*cp
 zcomp=1/(1/(rr+1/(s*cz))+s*ch)
 rl=1.007539/load
 plant=25*rl*(1+s*C*esr)/(1+s*C*rl)
 loop=245e-6*zcomp*plant*(100000/(100000+26100))
 # Conservative extra switching delay fs/2 pole, beyond TI's first-order model.
 loop/=1+s/(2*np.pi*fs/2)
 mag=np.abs(loop);i=np.flatnonzero((mag[:-1]>=1)&(mag[1:]<1))
 assert len(i)==1
 k=i[0];fc=float(f[k]);pm=180+float(np.angle(loop[k],deg=True))
 corners.append(dict(load_A=load,capacitance_F=C,esr_ohm=esr,R_multiplier=rt,Cseries_multiplier=ct,Cparallel_multiplier=cp,crossover_Hz=fc,phase_margin_degrees=pm))
vmin=.791*(1+26100*.99/(100000*1.01));vmax=.807*(1+26100*1.01/(100000*.99))
result=dict(source='TI TPS54618 Rev F Figure 35 and equations 12-21; voltage-reference limits from electrical characteristics',scope='Analytical design check, not measured loop stability',nominal_output_V=.799*(1+26100/100000),setpoint_tolerance_V=[vmin,vmax],switching_frequency_Hz=fs,inductor_uH=1.0,inductor_ripple_at_3V3_A=1.007539*(3.3-1.007539)/(3.3*1.0e-6*fs),soft_start_nominal_s=10e-9*.799/2e-6,bulk_capacitance_nominal_F=.00136,bulk_ESR_parallel_max_ohm=.003,compensation=dict(R_ohm=9090,Cseries_F=100e-9,Cparallel_F=470e-12),crossover_range_Hz=[min(c['crossover_Hz'] for c in corners),max(c['crossover_Hz'] for c in corners)],minimum_phase_margin_degrees=min(c['phase_margin_degrees'] for c in corners),corners=corners,hardware_validation=['Measure core voltage at FPGA under load and during configuration; required 0.95..1.05 V at device.','Verify startup, brownout/program reset, switching ripple, load-step response and thermal rise.','TPS54618 has 6 A stage rating, but motherboard 3.3 V/2 A regulator and shared 5 V/1.1 A input PTC limit usable application power; 6 A core is not a motherboard power entitlement.','Use an application-specific AMD power estimate before enabling high utilization/clocks.'])
assert .95<vmin<vmax<1.05
assert result['minimum_phase_margin_degrees']>50
(R/'review/core-power-analysis.json').write_text(json.dumps(result,indent=2)+'\n')
print({k:v for k,v in result.items() if k not in ['corners','hardware_validation']})
