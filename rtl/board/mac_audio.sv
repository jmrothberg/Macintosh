// First-order one-bit DAC for the core's signed 11-bit audio output.
// Clock from the core domain. The carrier's analogue path must filter the
// high-rate pulse-density stream; acoustic/electrical acceptance is pending.
module mac_audio(input logic clk,reset,input logic [10:0] sample,
 output wire pwm,output wire amplifier_enable);
 logic [11:0] accumulator;
 wire [10:0] biased={~sample[10],sample[9:0]};
 always_ff @(posedge clk) begin
  if(reset) accumulator<=0;
  else accumulator<={1'b0,accumulator[10:0]}+{1'b0,biased};
 end
 assign pwm=accumulator[11];
 assign amplifier_enable=!reset;
endmodule
