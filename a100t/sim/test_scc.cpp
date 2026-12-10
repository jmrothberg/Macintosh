#include "Vscc.h"
#include "verilated.h"
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cstring>
Vscc t;
unsigned checks=0;
void check(bool ok,const char* why){++checks;if(!ok){fprintf(stderr,"FAIL: %s\n",why);exit(1);}}
bool capture=false; int capture_channel=0, sample_in=0, sample_bit=-1; unsigned sampled=0;
std::vector<unsigned> serial_bytes;
void tick(int n=1){while(n--){t.clk=0;t.eval();t.clk=1;t.eval();
 if(capture){
  bool pin=capture_channel?t.txd:t.txd_b;
  if(sample_bit<0){if(!pin){sample_bit=0;sample_in=282;sampled=0;}}
  else if(--sample_in==0){
   if(sample_bit>=1 && sample_bit<=8)sampled|=unsigned(pin)<<(sample_bit-1);
   if(sample_bit==9){check(pin,"stream UART stop bit");serial_bytes.push_back(sampled);sample_bit=-1;}
   else {++sample_bit;sample_in=564;}
  }
 }
}}
void bus(bool write,int rs,int value=0){t.cs=0;tick(8);t.rs=rs;t.we=write;t.wdata=value;t.cs=1;t.cen=1;t.cep=1;tick(8);t.cs=0;t.we=0;tick(8);}
void wr(int channel,int reg,int value){bus(true,channel,reg);bus(true,channel,value);}
unsigned rd(int channel,int reg=0){if(reg)bus(true,channel,reg);t.rs=channel;t.we=0;t.cs=1;t.cen=0;tick(2);unsigned v=t.rdata;t.cen=1;tick(2);t.cs=0;tick(8);return v;}
void command(int channel,int value){bus(true,channel,value);}
void frame(int ch,unsigned expected){
 auto level=[&](){return ch?t.txd:t.txd_b;};
 tick(240);check(!level(),"UART start bit");
 unsigned received=0;
 for(int bit=0;bit<8;bit++){tick(564);received|=unsigned(level())<<bit;}
 tick(564);check(level(),"UART stop bit");check(received==expected,"serialized byte matches CPU write");
 tick(564);
}
void reset(){t.reset_hw=1;t.cs=0;t.we=0;t.cen=t.cep=1;t.rxd=1;t.cts=t.cts_b=1;t.dcd_a=t.dcd_b=0;tick(8);t.reset_hw=0;tick(32);}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);reset();
 if(argc>1 && !std::strcmp(argv[1],"--printer-regression")){
  // Original ROM printer-port settings observed in the full-system trace:
  // 9600 baud, eight data bits, two stop bits, transmit interrupts enabled.
  t.cts=t.cts_b=0;wr(0,15,0);wr(1,15,0);command(0,0x10);command(1,0x10);
  wr(0,4,0x4c);wr(0,3,0xc1);wr(0,5,0x6a);wr(0,12,10);wr(0,13,0);
  wr(0,1,0x17);wr(0,9,0x0a);tick(20000);bus(true,2,0x1b);tick(64);
  check(!t._irq,"printer byte completion interrupt must reach the ROM");
  check((rd(0,2)&14)==0,"printer completion selects ROM channel B handler");
  bus(true,2,0x40);check(t._irq,"next byte acknowledges the previous completion");
  tick(50000);check(!t._irq,"second printer byte completes without polling mouse input");
  command(0,0x28);tick(50000);check(t._irq && (rd(0,1)&1),"printer request drains and interrupt acknowledges");
  puts("PASS original-ROM 9600 8N2 printer completion regression");return 0;
 }

 check((rd(0)&0x24)==0x24,"printer is offline and transmit buffer empty");
 check((rd(1)&0x24)==0x24,"modem is offline and transmit buffer empty");
 for(int ch=0;ch<2;ch++){
  reset();wr(ch,15,0);wr(1-ch,15,0);command(ch,0x10);command(1-ch,0x10);
  wr(ch,9,8);wr(ch,4,0x44);wr(ch,5,0x68);wr(ch,12,0);wr(ch,13,0);wr(ch,1,2);tick(20000);
  check(t._irq,"enabling TxIE on an empty buffer does not invent a transmit interrupt");
  // Auto-enables blocks a buffered byte until /CTS is asserted. RR0 must
  // describe the holding register, and RR1 must not claim all bytes sent.
  wr(ch,3,0x20);bus(true,ch|2,0x55);
  check(!(rd(ch)&4),"offline auto-enabled byte remains buffered");
  check(!(rd(ch,1)&1),"buffered byte is not all sent");
  tick(2000);check(t._irq,"no completion while auto-enable prevents transfer");
  if(ch)t.cts=0;else t.cts_b=0;tick(8);
  check(rd(ch)&4,"holding register empties into serializer");
  check(!t._irq,"transmit interrupt after holding buffer empties on both channels");
  check(rd(1,3)&(ch?0x10:2),"RR3 reports correct channel pending");
  check((rd(0,2)&0x0e)==(ch?8:0),"RR2 dispatches the original ROM to the correct transmit handler");
  check(!(rd(ch,1)&1),"serializer is still sending when buffer is empty");
  command(ch,0x28);check(t._irq,"WR0 Reset Tx Pending acknowledges interrupt");
  frame(ch,0x55);
  tick(8000);check(rd(ch,1)&1,"all sent after frame drains");
  // Dedicated data address and indirect WR8 both work, without duplicate
  // bytes when a CPU access spans several clock-enable strobes.
  wr(ch,8,0xa5);tick(20);check(!t._irq,"WR8 produces a new transmit interrupt");
  command(ch,0x28);frame(ch,0xa5);tick(8000);check(t._irq,"acknowledged completion stays cleared");
  check(rd(ch,1)&1,"WR8 frame drains");
  bus(true,ch|2,0x5a);tick(20);check(!t._irq,"next byte rearms TxIP");
  wr(ch,9,ch?0x88:0x48);check(t._irq,"channel reset clears transmit pending");
 }
 // Masking interrupts must not change the peripheral pin status or create
 // a completion merely by enabling TxIE.
 reset();wr(0,15,0);wr(1,15,0);wr(0,4,0x44);wr(0,5,0x68);tick(20000);
 wr(0,1,2);bus(true,2,0x66);tick(20);
 check(t._irq,"MIE masks CPU request");check(rd(1,3)&2,"MIE does not erase pending status");
 wr(0,9,8);check(!t._irq,"MIE exposes existing completion");command(0,0x28);
 check(t._irq,"acknowledgement clears exposed completion");
 // Status is frozen during a pending external interrupt, then samples the
 // new pin level after acknowledgement. Test both channels, independently.
 for(int ch=0;ch<2;ch++){
  reset();wr(ch,15,0x20);wr(1-ch,15,0);command(ch,0x10);command(1-ch,0x10);
  wr(ch,9,8);wr(ch,1,1);
  if(ch)t.cts=0;else t.cts_b=0;tick(16);
  check(!t._irq,"CTS edge creates external/status interrupt");
  check(!(rd(ch)&0x20),"CTS latch captures active edge");
  if(ch)t.cts=1;else t.cts_b=1;tick(16);
  check(!(rd(ch)&0x20),"CTS latch remains frozen while interrupt pending");
  command(ch,0x10);tick(16);command(ch,0x10);tick(16);
  check(rd(ch)&0x20,"CTS reflects disconnected state after acknowledgement");
  check(t._irq,"CTS acknowledgement stops interrupt");
 }
 // Mouse axes share the SCC DCD external/status interrupt paths. Preserve
 // both directions and acknowledgements while CTS remains disconnected.
 reset();wr(0,9,8);
 for(int ch=0;ch<2;ch++){
  wr(ch,15,8);wr(ch,1,1);command(ch,0x10);
  if(ch)t.dcd_a=1;else t.dcd_b=1;tick(16);check(!t._irq,"mouse DCD edge interrupts");
  check(rd(ch)&8,"mouse DCD is visible in RR0");command(ch,0x10);tick(16);
  check(t._irq,"mouse status interrupt acknowledges");
  if(ch)t.dcd_a=0;else t.dcd_b=0;tick(16);check(!t._irq,"reverse mouse DCD edge interrupts");
  command(ch,0x10);tick(16);check(t._irq,"reverse mouse status acknowledges");
  wr(ch,1,0);
 }
 // A sustained interrupt-driven stream exercises the holding register while
 // the previous byte is still being serialized, as original print drivers do.
 for(int ch=0;ch<2;ch++){
  reset();t.cts=t.cts_b=0;wr(0,15,0);wr(1,15,0);
  command(0,0x10);command(1,0x10);wr(ch,9,8);wr(ch,4,0x44);
  wr(ch,5,0x68);wr(ch,12,0);wr(ch,13,0);wr(ch,1,2);tick(20000);
  capture_channel=ch;sample_bit=-1;serial_bytes.clear();capture=true;
  unsigned sent=1;bus(true,ch|2,0x31);
  for(unsigned budget=0;budget<2000000 && (sent<256 || !(rd(ch,1)&1));budget+=8){
   if(!t._irq){
    if(sent<256){bus(true,ch|2,(sent*73+0x31)&255);++sent;}
    else command(ch,0x28);
   }
   tick(8);
  }
  capture=false;
  check(sent==256 && serial_bytes.size()==256,"all interrupt-driven print bytes complete");
  for(unsigned i=0;i<serial_bytes.size();i++)check(serial_bytes[i]==((i*73+0x31)&255),"print stream preserves byte order/data");
  check(rd(ch,1)&1,"print stream drains completely");
 }
 printf("PASS SCC: %u checks; both ports, offline handshake, TxIP, WR8, resets, mouse DCD\n",checks);
}
