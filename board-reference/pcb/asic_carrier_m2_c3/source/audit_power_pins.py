"""Independent pin-number checks transcribed from manufacturer pin-function tables."""
from pathlib import Path
import sys,json
import pcbnew as p
r=Path(__file__).resolve().parents[1]
board=Path(sys.argv[1]) if len(sys.argv)>1 else r/'jmr_carrier_c3.kicad_pcb'
b=p.LoadBoard(str(board));fs={f.GetReference():f for f in b.GetFootprints()}
checks={
'U2':({'1':'GND','2':'VCORE_REG','3':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/tlv761.pdf'),
'D12':({'1':'VDD_IO','2':'VCORE_REG'},'https://assets.nexperia.com/documents/data-sheet/PMEG2010ER.pdf'),
'U4':({'1':'GND','2':'FTDI_XI','3':'FTDI_XO','4':'FTDI_PHY_3V3','5':'GND','6':'FTDI_REF','7':'USB_CON_DM','8':'USB_CON_DP','9':'FTDI_PLL_3V3','10':'GND','11':'GND','12':'FTDI_1V8','13':'GND','14':'FTDI_RESET_N','15':'GND','16':'PROG_TCK_RAW','17':'PROG_TDI_RAW','18':'PROG_TDO_IN','19':'PROG_TMS_RAW','20':'CONSOLE_3V3','21':'PROG_TDO_OE_N','25':'GND','31':'CONSOLE_3V3','35':'GND','37':'FTDI_1V8','38':'CONSOLE_TX_RAW','39':'CONSOLE_RX','42':'CONSOLE_3V3','47':'GND','49':'FTDI_1V8','50':'CONSOLE_3V3','51':'GND','56':'CONSOLE_3V3','63':'','64':'FTDI_1V8'},'https://ftdichip.cn/Support/Documents/DataSheets/ICs/DS_FT2232H.pdf'),
'U28':({'1':'GND','2':'PROG_TCK_RAW','3':'GND','4':'PROG_TCK_DRV','5':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/sn74lvc1g125.pdf'),
'U29':({'1':'GND','2':'PROG_TDI_RAW','3':'GND','4':'PROG_TDI_DRV','5':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/sn74lvc1g125.pdf'),
'U30':({'1':'GND','2':'PROG_TMS_RAW','3':'GND','4':'PROG_TMS_DRV','5':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/sn74lvc1g125.pdf'),
'U31':({'1':'PROG_TDO_OE_N','2':'KB_TDO','3':'GND','4':'PROG_TDO_DRV','5':'CONSOLE_3V3'},'https://www.ti.com/lit/ds/symlink/sn74lvc1g125.pdf'),
'U24':({'1':'','2':'RESET_N','3':'GND','4':'RESET_LED_N','5':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/sn74lvc1g17.pdf'),
'U27':({'1':'','2':'RAILS_GOOD','3':'GND','4':'RAILS_LED_H','5':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/sn74lvc1g17.pdf'),
'U25':({'1':'RAILS_GOOD','2':'GND','3':'VDD_IO','4':'','5':'CORE_LED_SENSE','6':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/tps3808.pdf'),
'U26':({'1':'RAILS_GOOD','2':'GND','3':'VDD_IO','4':'','5':'VDD_IO','6':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/tps3808.pdf'),
'U23':({'1':'KB_HOST_STATUS_N','3':'GND','4':'GND','5':'VDD_IO','6':'VDD_IO','18':'GND','27':'GND','28':'KB_HOST_RX','31':'USB_KB_DP','32':'USB_KB_DM','37':'VDD_IO','38':'VDD_IO','41':'VDD_IO','42':'VDD_IO','45':'VDD_IO'},'https://www.wch-ic.com/downloads/CH9350DS_PDF.html'),
'U11':({'1':'GND','2':'V5','3':'ISO_5V','5':'ISO_GND','6':'','7':''},'https://www.tracopower.com/overview/trn1sm'),
'U1':({'1':'VDD_IO','2':'V5','3':'V5','4':'GND','5':'BUCK_SW','6':'BUCK_BST'},'https://www.diodes.com/datasheet/download/AP63200-AP63201-AP63203-AP63205.pdf'),
'U6':({'1':'RESET_ALL_N','2':'GND','3':'RESET_BUTTON_N','4':'CT_U6','5':'CORE_SENSE','6':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/tps3808.pdf'),
'U7':({'1':'RESET_ALL_N','2':'GND','3':'RESET_BUTTON_N','4':'CT_U7','5':'VDD_IO','6':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/tps3808.pdf'),
'U20':({'1':'KB_5V','2':'GND','3':'KB_FAULT_N','4':'VDD_IO','5':'V5'},'https://www.ti.com/lit/gpn/TPS2051C'),
'U19':({'1':'AUDIO_FILTER','2':'AUDIO_ON','3':'GND','4':'AUD_SD','5':'VDD_IO'},'https://www.ti.com/lit/ds/symlink/sn74lvc1g66.pdf')}
report=[]
for ref,(pins,url) in checks.items():
 actual={pad.GetNumber():('' if pad.GetNetname().startswith('unconnected-') else pad.GetNetname()) for pad in fs[ref].Pads()}
 errors={k:{'expected':v,'actual':actual.get(k)} for k,v in pins.items() if actual.get(k)!=v}
 report.append({'ref':ref,'source':url,'checked_pins':pins,'mismatches':errors})
(r/'review/manufacturer-pin-audit.json').write_text(json.dumps(report,indent=2))
assert not any(c['mismatches'] for c in report),report
print('PASS: independent manufacturer-table checks for',len(checks),'critical parts')
