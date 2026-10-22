#include <iostream>
#include <stdexcept>
#include "Vgcr_test.h"
#include "verilated.h"
#include "sd_card.h"
Vgcr_test t;SdCard sd;uint64_t cycles;unsigned rejects=0;
void tick(){t.clk=0;t.eval();t.clk=1;t.eval();uint8_t b=1;sd.step(t.sd_cs_n,t.sd_sck,t.sd_mosi,&b);t.sd_miso=b;t.eval();cycles++;rejects+=t.reject;}
int main(){sd.present=true;sd.image.resize(409600);for(unsigned i=0;i<sd.image.size();i++)sd.image[i]=(i*37+(i>>8)*13)^(i>>16);t.reset=1;t.sd_miso=1;for(int i=0;i<10;i++)tick();t.reset=0;unsigned seen=0;
while(cycles<15000000&&seen!=4095){tick();if(t.sector_valid){unsigned base=t.sector_addr;for(unsigned i=0;i<512;i++){t.buf_addr=i;tick();tick();if(t.buf_data!=sd.image[base+i])throw std::runtime_error("GCR payload mismatch");}seen|=1<<(base/512);std::cout<<"sector "<<base/512<<" checked\n";}}
std::cout<<"sectors="<<seen<<" rejects="<<rejects<<" cycles="<<cycles<<"\n";return seen==4095&&rejects==0?0:1;}
