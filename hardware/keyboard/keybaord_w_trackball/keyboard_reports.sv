// New Macintosh preparation: preserve the CH9350L UART waveform verbatim.
// This is a combinational pin bridge, not a UART receiver or USB host.
// UART synchronization, framing and report decoding belong in the main FPGA.
// No repeat generator: the guest OS receives actual held-key state.
module keyboard_reports(input wire clk25, input wire host_rx, output wire uart_tx);
    assign uart_tx = host_rx;
endmodule
