#include "Vps2_kbd.h"
#include "verilated.h"
#include <cstdio>
#include <cstdlib>
Vps2_kbd t;
void tick(){t.clk=0;t.eval();t.clk=1;t.eval();}
void event(int code,bool down){for(int i=0;!t.key_ready && i<100;i++)tick();if(!t.key_ready){puts("FAIL not ready");exit(1);}t.ps2_key=code|(down?512:0);t.key_valid=1;tick();t.key_valid=0;tick();}
int poll(){t.data_out=0x14;t.strobe_out=1;tick();t.strobe_out=0;for(int i=0;i<5000;i++){t.clk=0;t.eval();if(t.strobe_in){int v=t.data_in;tick();return v;}tick();}puts("FAIL response timeout");exit(1);}
void expect(int v){int got=poll();if(got!=v){printf("FAIL reply got %02x expected %02x\n",got,v);exit(1);}}
int main(){t.ce=1;t.reset=1;tick();t.reset=0;t.key_valid=0;t.strobe_out=0;tick();
event(0x1c,1);if(t.key_ready){puts("FAIL accepted second key while occupied");return 1;}expect(0x01);event(0x1c,0);expect(0x81);
event(0x12,1);expect(0x71);event(0x12,0);expect(0xf1);
event(0x11,1);expect(0x6f);event(0x11,0);expect(0xef);
event(0x11f,1);expect(0x75);event(0x11f,0);expect(0xf5);
// Extended arrow prefix holds backpressure until both bytes are consumed.
event(0x16b,1);expect(0x79);if(t.key_ready){puts("FAIL early ready on prefix");return 1;}expect(0x0d);
event(0x16b,0);expect(0x79);expect(0x8d);
expect(0x7b);puts("PASS Mac keyboard bridge: acknowledged events, modifiers, releases, multi-byte prefix backpressure");}
