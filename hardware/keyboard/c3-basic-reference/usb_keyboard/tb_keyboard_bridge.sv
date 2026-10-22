`timescale 1ns/1ps
// Short clocks so the repeat timer can be checked quickly.
module tb_keyboard_bridge;
 localparam integer BT=16;
 reg clk=0; always #20 clk=~clk;
 reg host_rx=1; wire tx;
 keyboard_bridge #(.BIT_TICKS(BT),.REPEAT_DELAY(4000),.REPEAT_PERIOD(800))
  dut(.clk25(clk),.host_rx(host_rx),.uart_tx(tx));
 task send(input [7:0] b); integer i; begin
  host_rx=0; repeat(BT) @(posedge clk);
  for(i=0;i<8;i=i+1) begin host_rx=b[i]; repeat(BT) @(posedge clk); end
  host_rx=1; repeat(BT) @(posedge clk);
 end endtask
 task frame(input integer n, input [8*16-1:0] bytes); integer k; begin
  for(k=0;k<n;k=k+1) send(bytes[8*(n-1-k)+:8]);
 end endtask
 integer got=0;
 always begin : rx
  reg [7:0] v; integer i;
  @(negedge tx); repeat(BT/2) @(posedge clk);
  for(i=0;i<8;i=i+1) begin repeat(BT) @(posedge clk); v[i]=tx; end
  repeat(BT) @(posedge clk);
  got=got+1; $display("OUT 0x%02h '%c'", v, (v>=32 && v<127)?v:8'h2e);
 end
 initial begin
  repeat(20) @(posedge clk);
  frame(12, 96'h57ab01_000004000000000000); // A down
  repeat(6000) @(posedge clk);              // hold: first a, then a repeat
  frame(12, 96'h57ab01_000000000000000000); // release
  repeat(2000) @(posedge clk);
  frame(4, 32'h57ab80ff);                    // Caps Lock light on
  frame(12, 96'h57ab01_000004000000000000); // A -> A
  frame(12, 96'h57ab01_000000000000000000);
  frame(4, 32'h57ab80fd);                    // Caps Lock light off
  frame(12, 96'h57ab01_000004000000000000); // A -> a
  frame(12, 96'h57ab01_000000000000000000);
  frame(12, 96'h57ab01_00002a000000000000); // Backspace
  frame(12, 96'h57ab01_000000000000000000);
  frame(12, 96'h57ab01_000029000000000000); // Esc
  frame(12, 96'h57ab01_000000000000000000);
  repeat(4000) @(posedge clk);
  $display("total %0d", got);
  $finish;
 end
endmodule
