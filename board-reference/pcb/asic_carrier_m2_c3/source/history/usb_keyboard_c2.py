"""CH9350L USB host, state 2 one-way reports, hardware ASCII translation in U3."""
def apply(d):
 by={c['ref']:c for c in d.PARTS}
 d.PARTS[:]=[c for c in d.PARTS if c['ref'] not in ['J10','U21','R61','R62']]
 by['J2'].update(value='USB KEYBOARD HOST',pins={'1':'KB_5V','2':'USB_KB_DM','3':'USB_KB_DP','4':'GND','5':'GND'},note='Genuine USB HID keyboard host via CH9350L. PERIBOARD-409 target; qualify physical unit. No PS/2 wiring or 5 V data pull-ups.')
 by['D8']['pins']={'1':'USB_KB_DP','2':'GND','3':'USB_KB_DM','4':'USB_KB_DM','5':'KB_5V','6':'USB_KB_DP'}
 by['C56'].update(value='220u',footprint='Capacitor_SMD:CP_Elec_6.3x7.7',note='USB host VBUS bulk capacitor; polarized 16 V. Place beside J2 and current-limited switch.')
 by['U3']['pins'].update({'11':'KB_HOST_RX','12':'KB_HOST_STATUS_N'})
 by['U3']['names'].update({'11':'HOST_REPORT_RX','12':'HOST_LED1_N'})
 by['U3']['note']='Program keyboard_usb.bit: CH9350L state-2 report parser, HID-to-ASIC bytes and typematic. JTAG retains 3.3 V programming.'
 pins={n:None for n in range(1,49)}
 pins.update({1:'KB_HOST_STATUS_N',3:'GND',4:'GND',5:'VDD_IO',6:'VDD_IO',18:'GND',27:'GND',28:'KB_HOST_RX',31:'USB_KB_DP',32:'USB_KB_DM',37:'VDD_IO',38:'VDD_IO',41:'VDD_IO',42:'VDD_IO',45:'VDD_IO'})
 names={1:'LED1_N',2:'LED2_N',3:'RST_HIGH',4:'S0_LOW',5:'S1_HIGH',6:'XOSC_HIGH_INTERNAL',7:'DEBUG_NC',16:'XI_NC',17:'XO_NC',18:'GND',21:'IO1_NC',22:'IO2_NC',23:'IO3_NC',24:'IO4_NC',26:'TNOW_NC',27:'RXD_LOW_ONEWAY',28:'TXD_REPORT',29:'HP_NC',30:'HM_NC',31:'DP_HOST',32:'DM_HOST',37:'BAUD1_HIGH',38:'BAUD0_HIGH',41:'VIN5_3V3_MODE',42:'VDD33',45:'SEL_HIGH_HOST',48:'LED0_NC'}
 types={n:('no_connect' if net is None else 'input') for n,net in pins.items()}
 for n in [1,28]:types[n]='output'
 for n in [18,41,42]:types[n]='power_in'
 for n in [31,32]:types[n]='bidirectional'
 d.part('U23','CH9350L USB HID HOST','Package_QFP:LQFP-48_7x7mm_P0.5mm',pins,[42,61],'11_usb_host',mpn='CH9350L',names=names,types=types,note='Require V2.3 or newer; host SEL=1, state 2 S1=1/S0=0, 115200 BAUD1=BAUD0=1, RXD grounded for one-way. Internal oscillator XOSC=1. 3.3 V mode ties VIN5 to VDD33. WCH CH9350DS v2.3 sections 5,7.1,7.2. Keyboard caps state is local; keyboard lock LEDs are not updated in one-way mode.')
 d.cap('C93','100n','VDD_IO','GND',[46,55],'11_usb_host')
 d.cap('C94','1u','VDD_IO','GND',[43,55],'11_usb_host')
 by['C62']['note']='Host rail bypass; place beside U23 VIN5/VDD33.'
