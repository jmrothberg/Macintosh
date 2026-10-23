`timescale 1ns/1ps
module tb_mac_keyboard_trackball;
 reg clk=0,reset=1,rx=1;always #5 clk=~clk;
 wire forwarded; keyboard_reports u3(.clk25(clk),.host_rx(rx),.uart_tx(forwarded));
 wire x1,y1,x2,y2,button;
 wire kv,fault,mv;wire [9:0] ke;wire [24:0] mouse;wire signed [7:0] wheel;
 mac_keyboard_trackball #(.CLK_HZ(1843200)) dut(.clk(clk),.reset(reset),.rx(forwarded),.key_ready(1'b1),.key_valid(kv),.key_event(ke),.fault(fault),.mouse(mouse),.mouse_valid(mv),.wheel(wheel));
 ps2_mouse mac_pointer(.clk(clk),.ce(1'b1),.reset(reset),.ps2_mouse(mouse),.x1(x1),.y1(y1),.x2(x2),.y2(y2),.button(button));
 integer mc=0,kc=0;reg [9:0] lastkey;reg [24:0] lastmouse;reg signed [7:0] lastwheel;
 always @(posedge clk) begin
  if(mv)begin mc=mc+1;lastmouse=mouse;lastwheel=wheel;end
  if(kv)begin kc=kc+1;lastkey=ke;end
 end
 task byte_tx(input [7:0] b);integer i;begin
  @(negedge clk);rx=0;repeat(16)@(negedge clk);
  for(i=0;i<8;i=i+1)begin rx=b[i];repeat(16)@(negedge clk);end
  rx=1;repeat(16)@(negedge clk);
 end endtask
 task header(input [7:0] id);begin byte_tx('h57);byte_tx('hab);byte_tx(id);end endtask
 task keyboard(input [7:0] mods,input [7:0] key);begin
  header(1);byte_tx(mods);byte_tx(0);byte_tx(key);repeat(5)byte_tx(0);
 end endtask
 task pause;begin repeat(2200)@(negedge clk);end endtask
 initial begin
  repeat(5)@(negedge clk);reset=0;
  keyboard(0,4);pause();if(kc!=1 || lastkey!=10'h21c)$fatal(1,"A make missing");
  header(2);byte_tx(1);byte_tx('hff);byte_tx('hfe);byte_tx('hff);pause();
  if(mc!=1 || lastmouse[15:8]!=8'hff || lastmouse[23:16]!=2 || lastmouse[7:0]!=8'h19 || lastwheel!=-1)$fatal(1,"signed motion/buttons/wheel");
  repeat(50000)@(negedge clk);
  if(button!==0 || x1!==1 || x2!==1 || y1!==0 || y2!==1)$fatal(1,"Mac quadrature/held click after U3");
  // Header-like payload must remain mouse data, never create keyboard packets.
  header(2);byte_tx('h57);byte_tx('hab);byte_tx(1);byte_tx(0);pause();
  if(mc!=2 || kc!=1 || lastmouse[23:16]!=8'hff || lastmouse[2:0]!=7)$fatal(1,"payload synchronization");
  header(2);repeat(4)byte_tx(0);pause();if(mc!=3 || lastmouse[0] || button!==1)$fatal(1,"button release");
  keyboard(0,0);pause();if(kc!=2 || lastkey!=10'h01c)$fatal(1,"A break missing");
  header('h80);byte_tx(2);pause();if(mc!=3 || kc!=2)$fatal(1,"status consumed as input");
  header(2);byte_tx(1);repeat(38000)@(negedge clk);if(mc!=3 || !fault)$fatal(1,"truncated frame published");
  header(2);byte_tx(0);byte_tx(127);byte_tx('h81);byte_tx(1);pause();
  if(mc!=4 || lastmouse[23:16]!=127 || lastmouse[15:8]!=127)$fatal(1,"timeout recovery/extreme motion");
  header(4);byte_tx('h57);byte_tx('hab);repeat(5)byte_tx(0);pause();if(mc!=4 || kc!=2)$fatal(1,"absolute report not skipped");
  header(2);byte_tx(0);byte_tx(1);byte_tx(2);byte_tx(0);pause();if(mc!=5)$fatal(1,"recovery after absolute");
  @(negedge clk);reset=1;repeat(4)@(negedge clk);if(mouse!=0 || kv || mv)$fatal(1,"reset");
  $display("PASS: U3-to-Mac quadrature/click chain, keyboard make/break, signed X/Y, buttons/release, wheel, embedded headers, status, timeout recovery, absolute skip, reset");$finish;
 end
 initial begin #5000000;$fatal(1,"test timeout");end
endmodule
