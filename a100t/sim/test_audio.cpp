#include "Vmac_audio.h"
#include "verilated.h"
#include <iostream>
#include <stdexcept>
static Vmac_audio t;
static void tick(){t.clk=0;t.eval();t.clk=1;t.eval();}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);
 for(int s:{-1024,-896,-1,0,1,889,1023}){
  t.reset=1;tick();if(t.pwm||t.amplifier_enable)throw std::runtime_error("reset mute");
  t.reset=0;t.sample=s&2047;unsigned high=0;
  for(int i=0;i<2048;i++){tick();high+=t.pwm;}
  if(high!=unsigned(s+1024)||!t.amplifier_enable)throw std::runtime_error("wrong audio polarity/density");
 }
 std::cout<<"PASS audio: signed polarity and exact pulse density for 7 levels, reset mute\n";
}
