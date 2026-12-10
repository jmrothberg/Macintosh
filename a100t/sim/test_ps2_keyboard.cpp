#include "Vmac_ps2_keyboard.h"
#include <verilated.h>
#include <cassert>
#include <cstdio>
Vmac_ps2_keyboard d;
void tick(int n=1){while(n--){d.clk=0;d.eval();d.clk=1;d.eval();}}
void bit(int v){d.ps2_data=v;d.ps2_clk=1;tick(8);d.ps2_clk=0;tick(8);d.ps2_clk=1;tick(8);}
void byte(unsigned v,bool corrupt=false){bit(0);int parity=1;for(int i=0;i<8;i++){bit((v>>i)&1);parity^=(v>>i)&1;}bit(parity^corrupt);bit(1);tick(8);}
void pop(unsigned v){assert(d.key_valid);assert(d.key_event==v);d.key_ready=1;tick();d.key_ready=0;tick();}
int main(){d.ps2_clk=d.ps2_data=1;d.reset=1;tick(10);d.reset=0;tick(10);
 byte(0x1c);byte(0xf0);byte(0x1c);byte(0xe0);byte(0x75);byte(0xe0);byte(0xf0);byte(0x75);
 assert(d.key_valid && d.key_event==0x21c);tick(100);assert(d.key_event==0x21c);
 pop(0x21c);pop(0x01c);pop(0x375);pop(0x175);assert(!d.key_valid && !d.fault);
 // Eight queued makes/release pairs while downstream is stalled.
 for(int i=0;i<8;i++){byte(0x32);byte(0xf0);byte(0x32);}for(int i=0;i<8;i++){pop(0x232);pop(0x032);}assert(!d.key_valid);
 byte(0x1c,true);assert(d.fault && !d.key_valid);
 byte(0x1c);pop(0x21c);assert(!d.key_valid);
 puts("PASS PS2 make/break, E0, queue backpressure, parity rejection/recovery");}
