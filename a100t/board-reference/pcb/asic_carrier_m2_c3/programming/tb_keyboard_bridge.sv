`timescale 1ns/1ps
module tb;
 reg clk=0,rst=0,pc=1,pd=1;wire tx;
 always #20 clk=~clk;
 keyboard_bridge dut(clk,rst,pd,pc,tx);
 integer count=0;reg [7:0] got[0:31];reg [7:0] byte_rx;integer j;
 always @(negedge tx) begin
   #13020;
   for(j=0;j<8;j=j+1)begin byte_rx[j]=tx;#8680;end
   if(tx!==1)$fatal(1,"UART stop bit");
   got[count]=byte_rx;count=count+1;
 end
 task bit_ps(input v);begin pd=v;#15000;pc=0;#15000;pc=1;end endtask
 task scan(input [7:0] v,input bad);integer i;begin
   bit_ps(0);for(i=0;i<8;i=i+1)bit_ps(v[i]);bit_ps((~^v)^bad);bit_ps(1);
   pd=1;#120000;
 end endtask
 task expect_count(input integer n);begin if(count!=n)$fatal(1,"count got %0d expected %0d",count,n);end endtask
 initial begin
   #1000;rst=1;#1000;
   scan(8'h1c,0);expect_count(1);if(got[0]!="a")$fatal;
   scan(8'hf0,0);scan(8'h1c,0);expect_count(1);
   scan(8'h12,0);scan(8'h59,0);scan(8'hf0,0);scan(8'h12,0);
   scan(8'h32,0);if(got[1]!="B")$fatal(1,"independent shifts");
   scan(8'hf0,0);scan(8'h59,0);scan(8'h58,0);scan(8'h58,0);
   scan(8'h21,0);if(got[2]!="C")$fatal(1,"caps repeat");
   scan(8'he0,0);scan(8'h6b,0);if(got[3]!=8'h11)$fatal(1,"left arrow");
   scan(8'h24,1);expect_count(4);
   scan(8'h14,0);scan(8'h21,0);if(got[4]!=3)$fatal(1,"ctrl c");
   scan(8'hf0,0);scan(8'h14,0);scan(8'h5a,0);if(got[5]!=13)$fatal(1,"enter");
   scan(8'haa,0);expect_count(6);
   bit_ps(0);bit_ps(1);pd=1;#2500000;
   scan(8'h29,0);expect_count(7);if(got[6]!=32)$fatal(1,"timeout recovery");
   $display("PASS PS2/UART: make, break, two shifts, caps, arrows, parity rejection, Ctrl-C, Enter, BAT, timeout");$finish;
 end
 initial begin #30000000;$fatal(1,"test timeout");end
endmodule
