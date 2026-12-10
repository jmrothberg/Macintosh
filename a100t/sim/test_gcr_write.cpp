#include <iostream>
#include <stdexcept>
#include "Vgcr_write_test.h"
#include "verilated.h"
#include "sd_card.h"
Vgcr_write_test t;SdCard sd;uint64_t cycles;
void tick(){t.clk=0;t.eval();t.clk=1;t.eval();uint8_t b=1;sd.step(t.sd_cs_n,t.sd_sck,t.sd_mosi,&b);t.sd_miso=b;t.eval();cycles++;}
int main(){sd.present=true;sd.image.resize(409600);for(unsigned i=0;i<sd.image.size();i++)sd.image[i]=(i*37+(i>>8)*13)^(i>>16);auto expected=sd.image;t.reset=1;t.sd_miso=1;for(int i=0;i<10;i++)tick();t.reset=0;
while(!t.sector_valid && cycles<15000000)tick();if(!t.sector_valid)throw std::runtime_error("no GCR sector");unsigned base=t.sector_addr;
// Prove the decoder/committer restores genuine payload, not a no-op same-data write.
for(unsigned i=0;i<512;i++)sd.image[base+i]^=255;
while(t.writes==0 && cycles<16000000)tick();
if(t.writes!=1 || sd.image!=expected)throw std::runtime_error("GCR writeback mismatch");
std::cout<<"PASS GCR encoder -> decoder -> registered committer -> SD CMD24: sector "<<base/512<<" and every neighbouring byte verified\n";}
