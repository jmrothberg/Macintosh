#include <iostream>
#include <fstream>
#include <stdexcept>
#include <iterator>
#include "Viwm_gcr_test.h"
#include "verilated.h"
#include "sd_card.h"
Viwm_gcr_test t;SdCard sd;uint64_t cycles;unsigned rejects=0;
void tick(){t.clk=0;t.eval();t.clk=1;t.eval();uint8_t b=1;sd.step(t.sd_cs_n,t.sd_sck,t.sd_mosi,&b);t.sd_miso=b;t.eval();cycles++;rejects+=t.reject;if(t.status&4)throw std::runtime_error("SD error");}
void ticks(unsigned n){while(n--)tick();}
void reg(unsigned n){t.selectIWM=1;t.cpuAddrRegHi=n;ticks(32);t.selectIWM=0;ticks(32);}
void control(unsigned address,bool value){t.SEL=address&1;reg(address&2?1:0);reg(address&4?3:2);reg(value?5:4);reg(7);reg(6);}
std::vector<uint8_t> load(const char*p){std::ifstream f(p,std::ios::binary);if(!f)throw std::runtime_error(p);return {std::istreambuf_iterator<char>(f),{}};}
void verify(const std::vector<uint8_t>& image,unsigned drive){
 reg(drive?11:10);control(4,false);t.SEL=0;reg(0);reg(2);reg(5);reg(6);
 unsigned seen=0;auto end=cycles+20000000;rejects=0;
 while(cycles<end&&seen!=4095){tick();if(t.sector_valid){unsigned base=t.sector_addr;for(unsigned i=0;i<512;i++){t.buf_addr=i;tick();tick();if(base+i>=image.size()||t.buf_data!=image[base+i])throw std::runtime_error("GCR payload mismatch drive="+std::to_string(drive)+" offset="+std::to_string(base+i));}seen|=1<<(base/512);}}
 std::cout<<"drive="<<drive<<" sectors="<<seen<<" rejects="<<rejects<<" cycles="<<cycles<<" fills="<<t.fills<<std::endl;
 if(seen!=4095||rejects)throw std::runtime_error("missing/corrupt sectors");
}
int main(int argc,char**argv){if(argc!=4)return 2;sd.present=true;sd.image=load(argv[1]);auto boot=load(argv[2]),game=load(argv[3]);t.reset=1;t.sd_miso=1;ticks(16);t.reset=0;
 while(!t.cache_ready&&cycles<100000000)tick();if(!t.cache_ready)throw std::runtime_error("boot timeout");
 reg(9);verify(boot,0);
 while(!t.media_ready)tick();t.media_drive=1;t.media_index=1;t.media_cmd=2;tick();t.media_cmd=0;
 auto end=cycles+100000000;while(!t.media_done&&cycles<end)tick();if(!t.media_done)throw std::runtime_error("mount timeout");
 verify(game,1);verify(boot,0);verify(game,1);
 std::cout<<"PASS phased IWM two-drive GCR round trip"<<std::endl;
}
