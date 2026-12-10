"""Write exact-package constraints and an independent Vivado pin/bank check."""
from pathlib import Path
import json,csv
R=Path(__file__).resolve().parents[1]
plan=json.loads((R/'source/io_plan.json').read_text());pins={a['ball']:a for a in csv.DictReader((R/'evidence/vivado-package-pins.csv').open())}
xdc=[];tcl=['create_project -in_memory -part xc7a200tfbg484-1','set_property design_mode PinPlanning [current_fileset]','open_io_design -name card_io']
rows=[]
for ball,n in plan['assignments'].items():
 bank=pins[ball]['bank'];hr=n.startswith('HR_');std='LVCMOS18' if hr else 'LVCMOS33'
 assert bank=='13' if hr else bank in ['14','15','16','34','35'],(ball,n,bank)
 direction='INOUT' if n in ['I2C_SDA','I2C_SCL','HR_RWDS'] or n.startswith('HR_DQ') else 'IN' if n in ['SYS_CLK','RESET_N','UART_RX','SD_MISO','DIV_SEL0','DIV_SEL1'] or n.startswith('GPIO_IN') else 'OUT'
 tcl.append('create_port -direction '+direction+' {'+n+'}')
 xdc.extend(['set_property PACKAGE_PIN '+ball+' [get_ports {'+n+'}]','set_property IOSTANDARD '+std+' [get_ports {'+n+'}]'])
 if direction in ['OUT','INOUT']:xdc.extend(['set_property DRIVE 8 [get_ports {'+n+'}]','set_property SLEW '+('FAST' if hr else 'SLOW')+' [get_ports {'+n+'}]'])
 rows.append(dict(net=n,ball=ball,bank=bank,pin_function=pins[ball]['pin_function'],direction=direction,iostandard=std))
xdc.extend(['create_clock -name motherboard_clk -period 40.000 [get_ports SYS_CLK]','set_property CONFIG_VOLTAGE 3.3 [current_design]','set_property CFGBVS VCCO [current_design]','set_property BITSTREAM.CONFIG.SPI_BUSWIDTH 1 [current_design]'])
(R/'a200t_hyperram_pins.xdc').write_text('\n'.join(xdc)+'\n')
tcl+=xdc
tcl.extend(['report_io -file '+str(R/'evidence/vivado-io.rpt'),'report_drc -checks {BIVC-1 NSTD-1 UCIO-1} -file '+str(R/'evidence/vivado-io-drc.rpt'),'set errors [get_drc_violations -filter {SEVERITY == Error}]','if {[llength $errors]} {error "FPGA pin/bank check failed"}','exit'])
(R/'source/check_io.tcl').write_text('\n'.join(tcl)+'\n')
with (R/'review/io-plan.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('Wrote',len(rows),'independently checked signal assignments')
