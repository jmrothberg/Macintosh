`timescale 1ns/1ps
module tb;
 reg clk25=0,reset_n=0,host_rx=1,host_status_n=0;wire uart_tx;
 always #20 clk25=~clk25;
 localparam B=16;
 keyboard_bridge #(.BIT_TICKS(B),.FRAME_TIMEOUT(1000),.REPEAT_DELAY(100000),.REPEAT_PERIOD(10000),.DISCONNECT_TICKS(50000)) dut(.*);
 reg [7:0] got[0:511];integer n=0,checked=0;reg [7:0] sampled;
 initial forever begin
  @(negedge uart_tx);repeat(B/2)@(negedge clk25);
  if(uart_tx!==0)$fatal(1,"TX bad start");
  for(integer j=0;j<8;j=j+1)begin repeat(B)@(negedge clk25);sampled[j]=uart_tx;end
  repeat(B)@(negedge clk25);if(uart_tx!==1)$fatal(1,"TX bad stop");
  if(sampled==8'h1e)$fatal(1,"Reserved command prefix emitted");got[n]=sampled;n=n+1;
 end
 task send(input[7:0] b);begin
  @(negedge clk25);host_rx=0;repeat(B)@(negedge clk25);
  for(integer j=0;j<8;j=j+1)begin host_rx=b[j];repeat(B)@(negedge clk25);end
  host_rx=1;repeat(B)@(negedge clk25);
 end endtask
 task report(input[7:0] modif,k0,k1,k2,k3,k4,k5);begin
  send('h57);send('hab);send(1);send(modif);send(0);send(k0);send(k1);send(k2);send(k3);send(k4);send(k5);repeat(30)@(negedge clk25);
 end endtask
 task release_all;begin report(0,0,0,0,0,0,0);end endtask
 task expect_byte(input[7:0] b);integer timeout;begin
  timeout=0;while(n<=checked && timeout<4000)begin @(negedge clk25);timeout=timeout+1;end
  if(n<=checked)$fatal(1,"Missing byte %h at %0d",b,checked);
  if(got[checked]!==b)$fatal(1,"byte %0d expected %h got %h",checked,b,got[checked]);checked=checked+1;
 end endtask
 task quiet;begin repeat(2000)@(negedge clk25);if(n!=checked)$fatal(1,"Unexpected byte %h index %0d",got[checked],checked);end endtask
 task key(input[7:0] modif,k,b);begin report(modif,k,0,0,0,0,0);expect_byte(b);release_all;end endtask
 integer before_count;
 initial begin
  repeat(10)@(negedge clk25);reset_n=1;
  key(0,4,"a");key(2,4,"A");key(32,5,"B");
  report(0,57,0,0,0,0,0);release_all;quiet;key(0,4,"A");key(2,4,"a");
  report(0,57,0,0,0,0,0);release_all;quiet;
  key(1,6,3);key(0,40,13);key(0,42,8);key(0,41,27);key(0,43,9);key(0,76,127);
  key(0,80,'h11);key(0,79,'h12);key(0,82,'h13);key(0,81,'h14);
  // Exact BASIC command stream; modifiers become ASCII, never report bytes.
  key(2,19,"P");key(2,21,"R");key(2,12,"I");key(2,17,"N");key(2,23,"T");key(0,44," ");key(0,30,"1");key(2,46,"+");key(0,30,"1");key(0,40,13);
  report(0,4,5,6,7,8,9);expect_byte("a");expect_byte("b");expect_byte("c");expect_byte("d");expect_byte("e");expect_byte("f");
  report(0,4,5,6,7,8,9);quiet;release_all;
  report(0,1,1,1,1,1,1);quiet;release_all; // rollover rejection
  report(3,35,0,0,0,0,0);quiet;release_all; // Ctrl-^ cannot arm ASIC command parser
  report(4,4,0,0,0,0,0);quiet;release_all; // Alt suppressed
  send('h57);send('hab);send(2);send('h57);send('hab);send(1);send('hff);quiet;
  send('h57);send('hab);send(1);send(0);repeat(1100)@(negedge clk25);send(4);quiet; // truncated report timeout
  key(0,5,"b"); // resynchronization
  report(0,6,0,0,0,0,0);expect_byte("c");repeat(100200)@(negedge clk25);expect_byte("c");
  repeat(10200)@(negedge clk25);expect_byte("c");release_all;quiet;
  report(0,7,0,0,0,0,0);expect_byte("d");host_status_n=1;repeat(52000)@(negedge clk25);quiet;
  repeat(110000)@(negedge clk25);quiet;host_status_n=0;repeat(20)@(negedge clk25);key(0,8,"e");
  reset_n=0;repeat(10)@(negedge clk25);reset_n=1;quiet;key(0,9,"f");
  $display("PASS USB host report translator: ASCII, modifiers, Ctrl-C, BASIC command, arrows, six-key burst, duplicate suppression, rollover, framing timeout, reserved prefix, repeat/release, unplug/replug, reset. %0d bytes checked",checked);$finish;
 end
 initial begin #100000000;$fatal(1,"Test timeout");end
endmodule
