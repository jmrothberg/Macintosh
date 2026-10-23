`timescale 1ns/1ps
module tb_joystick;
 reg clk=0;always #5 clk=~clk;
 reg reset=1;tri1 scl,sda;reg pull_data=0,pull_clock=0,connected=1;
 assign sda=pull_data?1'b0:1'bz;assign scl=pull_clock?1'b0:1'bz;
 wire [24:0] mouse;wire present,fault;
 mac_joystick #(.CLK_HZ(4000000),.REPORT_CYCLES(4000),.STALE_CYCLES(400000)) dut(.*);
 reg [7:0] x=128,y=128,button=8;
 integer transactions=0;
 task start_bus;begin
  begin : wait_start
   forever begin @(negedge sda);if(scl===1'b1)disable wait_start;end
  end
 end endtask
 task recv(output reg [7:0] v);integer i;begin
  for(i=7;i>=0;i=i-1)begin @(posedge scl);#1;v[i]=sda;end
 end endtask
 task ack;begin @(negedge scl);pull_data=connected;@(posedge scl);@(negedge scl);pull_data=0;end endtask
 task send(input reg [7:0] v);integer i;begin
  for(i=7;i>=0;i=i-1)begin pull_data=connected && !v[i];@(posedge scl);@(negedge scl);end
  pull_data=0;@(posedge scl);@(negedge scl);
 end endtask
 initial begin : device
  reg [7:0] a,regno,v;
  forever begin
   start_bus();recv(a);if(a!=8'hb4)$fatal(1,"Wrong write address %h",a);ack();
   recv(regno);ack();start_bus();recv(a);if(a!=8'hb5)$fatal(1,"Wrong read address");ack();
   case(regno)8'h10:v=x;8'h11:v=y;8'h22:v=button;default:v=8;endcase
   send(v);transactions=transactions+1;
  end
 end
 task settle;begin repeat(260000)@(posedge clk);end endtask
 initial begin
  repeat(10)@(posedge clk);reset=0;settle();
  if(!present || mouse[23:8]!=0 || mouse[0])$fatal(1,"Neutral/connection failure %h",mouse);
  x=255;y=0;button=1;settle();
  if(!present || $signed(mouse[15:8])<=0 || $signed(mouse[23:16])<=0 || !mouse[0])$fatal(1,"Motion/drag failure %h",mouse);
  x=0;y=255;button=8;settle();
  if($signed(mouse[15:8])>=0 || $signed(mouse[23:16])>=0 || mouse[0])$fatal(1,"Reverse/release failure %h",mouse);
  connected=0;settle();
  if(present || mouse[23:8]!=0 || mouse[0])$fatal(1,"NACK must stop and release");
  // Stop the independent fixture before holding the physical bus low.
  disable device;pull_data=0;pull_clock=1;repeat(420000)@(posedge clk);
  if(present || mouse[0] || !fault)$fatal(1,"Stalled bus must release");
  $display("PASS joystick: I2C address/register transactions=%0d, neutral, velocity, drag, release, NACK, stalled bus",transactions);$finish;
 end
 initial begin #30000000;$fatal(1,"test timeout");end
endmodule
