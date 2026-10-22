#include "Vps2_mouse_host.h"
#include "verilated.h"
#include <iostream>
#include <stdexcept>
static Vps2_mouse_host t;
static bool device_clock=1,device_data=1;
static void ticks(unsigned n){while(n--){t.clock_in=device_clock&&!t.clock_low;t.data_in=device_data&&!t.data_low;t.clk=0;t.eval();t.clk=1;t.eval();}}
static void require(bool b,const char*s){if(!b)throw std::runtime_error(s);}
static void send(unsigned b,bool bad=false){
 unsigned parity=!(__builtin_popcount(b)&1);unsigned bits=(1u<<10)|(parity<<9)|(b<<1);if(bad)bits^=1u<<9;
 for(unsigned i=0;i<11;i++){device_data=(bits>>i)&1;device_clock=1;ticks(25);device_clock=0;ticks(25);}
 device_clock=device_data=1;ticks(30);
}
static unsigned receive(){
 unsigned wait=0;while(!t.clock_low&&wait++<20000)ticks(1);require(t.clock_low,"no host inhibit");
 while(t.clock_low&&wait++<30000)ticks(1);require(!t.clock_low&&t.data_low,"no request to send");
 ticks(25); // device observes the released high clock before generating its first falling edge
 unsigned value=0,parity=0;
 for(unsigned i=0;i<10;i++){
  device_clock=0;ticks(25);bool bit=!t.data_low;
  if(i<8){value|=bit<<i;parity^=bit;}
  else if(i==8)parity^=bit;
  else require(bit,"stop bit low");
  device_clock=1;ticks(25);
 }
 require(parity==1,"bad host parity");
 device_data=0;device_clock=0;ticks(25);device_clock=1;ticks(25);device_data=1;ticks(30);
 return value;
}
static void init(){require(receive()==0xff,"reset command");send(0xfa);send(0xaa);send(0x00);require(receive()==0xf4,"report-enable command");send(0xfa);require(t.ready,"mouse not ready");}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);t.reset=1;ticks(10);t.reset=0;init();
 unsigned old=t.packet;send(0x29);send(7);send(0xfd);require(t.packet!=old&&(t.packet&0xffffff)==0xfd0729,"signed packet/button mismatch");
 send(0x08);send(0);send(0);require((t.packet&0xffffff)==8,"button release mismatch");
 send(0xcb);send(255);send(255);require((t.packet&0xffffff)==9,"overflow/button handling mismatch");
 auto errors=t.errors;send(0x08,true);require(t.errors>errors&&!t.ready&&(t.packet&1)==0,"bad parity not rejected/released");
 init();errors=t.errors;send(0x08);ticks(1100);require(t.errors>errors&&!t.ready,"partial-packet timeout missing");
 init();errors=t.errors;
 device_data=0;device_clock=0;ticks(25);device_clock=device_data=1;ticks(500);
 require(t.errors>errors&&!t.ready,"partial-frame timeout missing");
 // No device: initialization retries and always releases both output wires.
 ticks(30000);require(t.errors>errors+1,"missing-device timeout missing");
 std::cout<<"PASS PS/2 reset/BAT/ID/F4, host parity, signed motion/button release, overflow, parity/frame/packet/device faults\n";
}
