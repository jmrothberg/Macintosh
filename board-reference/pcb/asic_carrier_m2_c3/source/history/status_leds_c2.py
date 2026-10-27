"""Independent bring-up indicators; never load the original core sense divider."""
def apply(d):
 sec='12_status_leds'
 for ref,src,dst,xy in [('U24','RESET_N','RESET_LED_N',[130,65]),('U27','RAILS_GOOD','RAILS_LED_H',[136,72])]:
  d.part(ref,'SN74LVC1G17DBVR',d.SOT5,{1:None,2:src,3:'GND',4:dst,5:'VDD_IO'},xy,sec,mpn='SN74LVC1G17DBVR',names={1:'NC',2:'A',3:'GND',4:'Y',5:'VCC'},types={1:'no_connect',2:'input',3:'power_in',4:'output',5:'power_in'},note='TI Schmitt buffer; LED current never flows through reset/supervisor outputs. Ioff partial-power-down protection. Status valid with 3.3 V supply present.')
 for ref,sense,mpn,xy in [('U25','CORE_LED_SENSE','TPS3808G01DBVR',[136,65]),('U26','VDD_IO','TPS3808G33DBVR',[130,72])]:
  d.part(ref,mpn,d.SOT6,{1:'RAILS_GOOD',2:'GND',3:'VDD_IO',4:None,5:sense,6:'VDD_IO'},xy,sec,mpn=mpn,names={1:'RESET_OD_N',2:'GND',3:'MR_HIGH',4:'CT_OPEN_20MS',5:'SENSE',6:'VDD'},types={1:'open_collector',2:'power_in',3:'input',4:'no_connect',5:'input',6:'power_in'},note='Independent status monitor only. MR tied high; CT intentionally open for nominal 20 ms release. Outputs wired together, high only when both supplies pass thresholds. Does not drive ASIC reset.')
 d.resistor('R92','2.15k','V5','POWER_LED_A',[43,23],sec)
 d.resistor('R93','1k','RAILS_LED_H','RAILS_LED_A',[43,28],sec)
 d.resistor('R94','1k','VDD_IO','RESET_LED_A',[43,33],sec)
 d.resistor('R95','10k','VDD_IO','RAILS_GOOD',[133,77],sec)
 d.resistor('R96','100k','VDD_CORE','CORE_LED_SENSE',[136,61],sec,note='Independent copy of core monitor divider: 100k/31.6k; does not load CORE_SENSE or change existing reset threshold.')
 d.resistor('R97','31.6k','CORE_LED_SENSE','GND',[140,61],sec)
 for ref,label,anode,cathode,mpn,xy in [('D9','POWER','POWER_LED_A','GND','APT2012SGC',[47,23]),('D10','RAILS OK','RAILS_LED_A','GND','APT2012SGC',[47,28]),('D11','RESET','RESET_LED_A','RESET_LED_N','APT2012SYCK',[47,33])]:
  d.part(ref,label,'LED_SMD:LED_0805_2012Metric',{1:cathode,2:anode},xy,sec,mpn=mpn,kind='diode',names={1:'K',2:'A'},note='Kingbright 0805; POWER/RAILS OK green, RESET yellow. Indicators are diagnostic, not calibrated voltage measurements.')
 for ref,xy in [('C95',[126,65]),('C96',[140,65]),('C97',[126,72]),('C98',[140,72])]:d.cap(ref,'100n','VDD_IO','GND',xy,sec,note='50 V X7R 0603, local bypass for corresponding status IC.')
