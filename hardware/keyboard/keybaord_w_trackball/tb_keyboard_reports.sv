`timescale 1ns/1ps
module tb_keyboard_reports;
 reg clk=0; always #20 clk=~clk;
 reg rx=1; wire tx;
 keyboard_reports dut(.clk25(clk),.host_rx(rx),.uart_tx(tx));
 task bit_value(input reg value);
 begin rx=value; #1; if(tx!==value) $fatal(1,"Lost UART level");
 #8679; if(tx!==value) $fatal(1,"Unstable UART level"); end endtask
 task send(input reg [7:0] value); integer i;
 begin bit_value(0); for(i=0;i<8;i=i+1) bit_value(value[i]); bit_value(1); end endtask
 integer n;
 initial begin
 #1; if(tx!==1) $fatal(1,"Idle must be high");
 // Exhaust all byte values, back-to-back, independent of clk25 phase.
 for(n=0;n<256;n=n+1) send(n[7:0]);
 // Break, idle and partial frames must also pass unchanged to the receiver.
 bit_value(0); bit_value(0); bit_value(1); send(8'h57); send(8'hab);
 $display("PASS: 256 UART bytes, idle, break and partial frame preserved"); $finish;
 end
endmodule
