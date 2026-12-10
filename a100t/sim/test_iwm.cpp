#include "Viwm.h"
#include "verilated.h"
#include <stdexcept>
#include <iostream>
static Viwm t;
static bool follow_eject=false;
static void tick(){
 t.clk=0;t.eval();t.clk=1;t.eval();
 if(follow_eject) t.insertDisk&=~t.diskEject;
}
static void check(bool b,const char*msg){if(!b)throw std::runtime_error(msg);}
static void reg(unsigned n){t.selectIWM=1;t.cpuAddrRegHi=n;for(int i=0;i<4;i++)tick();t.selectIWM=0;for(int i=0;i<4;i++)tick();}
static void control(unsigned address,bool value){
 t.SEL=address&1;reg(address&2?1:0);reg(address&4?3:2);reg(value?5:4);reg(7);reg(6);
}
// Read the Sony sense bit through the same IWM status register as the ROM.
static bool sense(unsigned address){
 t.SEL=address&1;reg(address&2 ? 1:0);reg(address&4 ? 3:2);reg(4);
 reg(13);reg(14);
 return (t.dataOut&0x80)!=0;
}
static void verify_return(unsigned drive){
 unsigned mask=1u<<drive;
 reg(drive ? 11:10);reg(9);
 control(4,true); // stop target motor
 control(1,true);
 check(!sense(6),"switch flag did not clear");
 follow_eject=true;control(6,true);follow_eject=false;
 check(sense(1),"ROM cannot see the empty drive");
 check(sense(6),"eject did not set switched");
 control(1,true);
 for(unsigned i=0;i<=0xffffff && (t.diskEject&mask);++i)tick();
 check(!(t.diskEject&mask),"drive did not settle");
 t.insertDisk|=mask;tick();tick();
 check(!sense(1),"ROM cannot see returned disk");
 check(sense(6),"return did not set switched for the ROM");
 control(1,true);check(!sense(6),"return cannot be acknowledged");
}
int main(int argc,char**argv){
 Verilated::commandArgs(argc,argv);t.cep=t.cen=t.cen16=1;t._cpuRW=1;t._cpuLDS=0;t.driveSel=1;
 t.insertDisk=3;t._reset=0;for(int i=0;i<10;i++)tick();t._reset=1;for(int i=0;i<10;i++)tick();
 // Apple SWIM reference, IWM mode: one MotorOn latch, routed by DriveSel.
 // Enable once; selecting external MUST NOT require another register9 access.
 reg(10);reg(9);
 control(4,false);check(t.diskMotor==1,"internal motor command changed external drive");
 control(2,false);check(t.cache_track==1 && t.cache_track_ext==0,"internal step changed external track");
 reg(11);control(4,false);check(t.diskMotor==3,"external motor did not start");
 control(2,false);check(t.cache_track==1 && t.cache_track_ext==1,"external step changed internal track");
 control(4,true);check(t.diskMotor==1,"external stop changed internal motor");
 control(6,true);check(t.diskEject==2,"external eject changed internal disk");
 // Status bit5 represents common MotorOn, regardless of selected drive.
 reg(13);reg(14);check(t.dataOut&0x20,"enabled status bit5 absent");
 reg(10);check(t.dataOut&0x20,"selecting internal lost MotorOn status");
 reg(8);check(!(t.dataOut&0x20),"MotorOff did not clear status bit5");
 reg(11);check(!(t.dataOut&0x20),"disabled latch incorrectly retained external enable");
 control(2,false);check(t.cache_track_ext==1,"disabled external accepted step");
 reg(10);control(2,false);check(t.cache_track==1,"disabled internal accepted step");
 // Common enable is not the Sony drive's independent physical motor register.
 check(t.diskMotor==1,"MotorOff incorrectly stopped physical Sony motor");
 reg(9);control(2,false);check(t.cache_track==2,"reenabling common latch failed");
 reg(8);reg(12);reg(14);check((t.dataOut&255)==255,"disabled data register must read all ones");
 // Start a fresh paired session and repeat the real eject/insert handshake.
 t._reset=0;t.insertDisk=3;tick();t._reset=1;tick();
 for(unsigned drive : {1,0,1,0})verify_return(drive);
 std::cout<<"PASS Sony ROM-visible disk-in-place and switched bits on repeated returns\n";
 std::cout<<"PASS IWM common MotorOn/DriveSel, status bit5, motor/step/eject isolation\n";
}
