#include <iostream>
#include "Vtrack_cache.h"
#include "verilated.h"
#include "sd_card.h"
#include <fstream>
#include <stdexcept>
static Vtrack_cache t; static SdCard sd; static unsigned long long cycles;
void tick(){t.clk=0;t.eval();t.clk=1;t.eval();uint8_t b=1;sd.step(t.sd_cs_n,t.sd_sck,t.sd_mosi,&b);t.sd_miso=b;t.eval();cycles++;}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);sd.present=true;sd.image.resize(409600);for(unsigned i=0;i<sd.image.size();i++)sd.image[i]=(i*37+(i>>8)*13)^(i>>16);t.reset=1;t.sd_miso=1;for(int i=0;i<10;i++)tick();t.reset=0;
 unsigned tested=0;for(int track: {0,1,15,16,31,32,47,48,63,64,79,0,79,20}){
 t.track=track;tick();auto start=cycles;while(!t.ready && cycles-start<15000000)tick();
 if(!t.ready){if(std::getenv("JMR_SD_BAD_R7")||std::getenv("JMR_SD_BAD_OCR")||std::getenv("JMR_SD_DROP_FIRST_READ_TOKEN")){std::cout<<"PASS fail-closed fault status="<<unsigned(t.status)<<" cycles="<<cycles<<"\n";return 0;}throw std::runtime_error("cache timeout");}
 unsigned base=0;for(int j=0;j<track;j++)base+=12-j/16;unsigned n=12-track/16;
 for(unsigned i=0;i<n*512;i++){t.addr=base*512+i;tick();tick();if(t.data!=sd.image[base*512+i])throw std::runtime_error("data mismatch");tested++;}
 std::cout<<"track "<<track<<" refill_cycles="<<cycles-start<<" bytes="<<n*512<<"\n";
 }
 auto expected=sd.image;const auto original=sd.image;
 for(unsigned sec: {0u,31u,236u,400u,799u}){
  for(unsigned w=0;w<256;w++){
   unsigned value=(sec*173+w*71)^0xa55a;
   t.wr_addr=sec*512+w*2;t.wr_data=value;t.wr_req=1;
   auto start=cycles;do{tick();}while(!t.wr_ack && cycles-start<2000000);
   if(!t.wr_ack){
    if(std::getenv("MAC_SD_REJECT_WRITE") && w==255 && t.write_error && !t.ready && sd.image==original){std::cout<<"PASS rejected SD write: no ACK, cache unavailable, disk unchanged\n";return 0;}
    throw std::runtime_error("write ACK timeout");
   }
   expected[sec*512+w*2]=value>>8;expected[sec*512+w*2+1]=value;
   t.wr_req=0;tick();tick();
  }
  if(sec==236){
   auto reads=sd.reads;
   if(!t.ready)throw std::runtime_error("write unnecessarily invalidated loaded track");
   for(unsigned i=0;i<512;i++){t.addr=sec*512+i;tick();tick();if(t.data!=expected[sec*512+i])throw std::runtime_error("cache patch mismatch");}
   if(sd.reads!=reads)throw std::runtime_error("write caused track refill");
  }
  if(sd.image!=expected)throw std::runtime_error("write payload or adjacent sector corruption");
 }
 if(t.writes!=5 || sd.writes!=5 || t.write_error)throw std::runtime_error("write count/error");
 t.reset=1;for(int i=0;i<10;i++)tick();t.reset=0;t.track=79;
 auto start=cycles;while(!t.ready && cycles-start<15000000)tick();
 if(!t.ready)throw std::runtime_error("reload after reset");
 for(unsigned i=0;i<512;i++){t.addr=799*512+i;tick();tick();if(t.data!=expected[799*512+i])throw std::runtime_error("persisted read mismatch");}
 t.wr_addr=1;t.wr_req=1;tick();tick();if(!t.write_error || t.wr_ack || t.ready)throw std::runtime_error("bad write not rejected");
 std::cout<<"PASS five SD writes, all bytes and neighbours, reset/readback, invalid write rejected\n";
 t.track=80;tick();if(t.ready)throw std::runtime_error("invalid track accepted");
 std::cout<<"PASS bytes="<<tested<<" SPI_reads="<<sd.reads<<" fills="<<t.fills<<" cycles="<<cycles<<"\n";
}
