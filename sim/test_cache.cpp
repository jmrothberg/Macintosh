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
 t.track=80;tick();if(t.ready)throw std::runtime_error("invalid track accepted");
 std::cout<<"PASS bytes="<<tested<<" SPI_reads="<<sd.reads<<" fills="<<t.fills<<" cycles="<<cycles<<"\n";
}
