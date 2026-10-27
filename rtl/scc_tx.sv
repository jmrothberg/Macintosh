// Asynchronous Z8530 one-byte transmit buffer and TxIP semantics.
// See Zilog UM0109, Transmit Interrupts and Transmit Buffer Empty Bit.
// UART serializer: upstream GPL-3.0-or-later wbuart32 txuart.v.
module scc_tx (
 input clk, reset, enable, interrupt_enable, reset_pending,
 input write_data, input [7:0] data,
 input auto_enable, cts_n, send_break,
 input [30:0] setup,
 output empty, all_sent, interrupt_pending, txd
);
 reg full=0, pending=0, uart_write=0;
 reg [7:0] buffer_data=0, uart_data=0;
 wire busy;
 wire transfer=full && enable && !busy && !uart_write && !(auto_enable && cts_n);
 assign empty=!full;
 assign all_sent=!full && !busy && !uart_write;
 assign interrupt_pending=pending && interrupt_enable;
 always @(posedge clk) begin
  if(reset) begin full<=0;pending<=0;uart_write<=0;buffer_data<=0;uart_data<=0;end
  else begin
   uart_write<=0;
   if(transfer) begin
    uart_data<=buffer_data;uart_write<=1;full<=0;
    if(interrupt_enable) pending<=1;
   end
   if(reset_pending) pending<=0;
   if(write_data) begin buffer_data<=data;full<=1;pending<=0;end
  end
 end
 txuart serial(.i_clk(clk),.i_reset(reset),.i_setup(setup),
  .i_break(send_break && enable),.i_wr(uart_write),.i_data(uart_data),
  .i_cts_n(1'b0),.o_uart_tx(txd),.o_busy(busy));
endmodule
