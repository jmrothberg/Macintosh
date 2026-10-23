// U3 keyboard bridge. CH9350L state 2, 115200 8N1, to the ASIC keyboard UART.
// Proven UART receiver and transmitter, plus one key at a time.
// Caps Lock follows the CH9350 status byte (57 AB 80), the same state as the key light.
module keyboard_bridge #(
 parameter integer BIT_TICKS=217,
 parameter integer REPEAT_DELAY=12500000,
 parameter integer REPEAT_PERIOD=833333
)(input wire clk25, host_rx, output wire uart_tx);
 reg [2:0] rx_sync=3'b111;
 always @(posedge clk25) rx_sync<={rx_sync[1:0],host_rx};
 reg [8:0] rx_timer=0; reg [3:0] rx_bit=0; reg [1:0] rx_state=0;
 reg [7:0] rx_shift=0, rx_byte=0; reg rx_valid=0;
 always @(posedge clk25) begin
  rx_valid<=0;
  case(rx_state)
   0:if(!rx_sync[2]) begin rx_timer<=BIT_TICKS/2-1;rx_state<=1;end
   1:if(rx_timer!=0) rx_timer<=rx_timer-1; else if(!rx_sync[2]) begin rx_timer<=BIT_TICKS-1;rx_bit<=0;rx_state<=2;end else rx_state<=0;
   2:if(rx_timer!=0) rx_timer<=rx_timer-1;else begin rx_shift[rx_bit]<=rx_sync[2];rx_timer<=BIT_TICKS-1;if(rx_bit==7)rx_state<=3;else rx_bit<=rx_bit+1;end
   3:if(rx_timer!=0)rx_timer<=rx_timer-1;else begin rx_state<=0;if(rx_sync[2])begin rx_byte<=rx_shift;rx_valid<=1;end end
  endcase
 end
 // Letters follow Shift and Caps Lock. Other keys follow Shift only.
 function automatic [7:0] ascii(input [7:0] key, input shift, input caps);
  reg [7:0] a; reg letter_shift;
  begin
   a=0; letter_shift=shift^caps;
   if(key>=8'd4 && key<=8'd29) a=(letter_shift?8'd65:8'd97)+key-8'd4;
   else case(key)
    8'd30:a=shift?"!":"1"; 8'd31:a=shift?"@":"2"; 8'd32:a=shift?"#":"3";
    8'd33:a=shift?"$":"4"; 8'd34:a=shift?"%":"5"; 8'd35:a=shift?"^":"6";
    8'd36:a=shift?"&":"7"; 8'd37:a=shift?"*":"8"; 8'd38:a=shift?"(":"9";
    8'd39:a=shift?")":"0"; 8'd40:a=8'd13; 8'd41:a=8'd27; 8'd42:a=8'd8;
    8'd43:a=8'd9; 8'd44:a=" "; 8'd45:a=shift?"_":"-"; 8'd46:a=shift?"+":"=";
    8'd47:a=shift?"{":"["; 8'd48:a=shift?"}":"]"; 8'd49:a=shift?"|":8'h5c;
    8'd51:a=shift?":":";"; 8'd52:a=shift?8'h22:8'h27; 8'd53:a=shift?"~":"`";
    8'd54:a=shift?"<":","; 8'd55:a=shift?">":"."; 8'd56:a=shift?"?":"/";
    8'd79:a=8'h12; 8'd80:a=8'h11; 8'd81:a=8'h14; 8'd82:a=8'h13;
    default:a=0;
   endcase
   ascii=a;
  end
 endfunction
 reg [1:0] fr=0; reg [2:0] fi=0;
 reg [7:0] mods=0, key=0, last_key=0, pend=0;
 reg pend_valid=0, caps=0, status_next=0;
 reg [23:0] repeat_timer=0;
 reg [9:0] tx_shift=10'h3ff; reg [3:0] tx_bits=0; reg [8:0] tx_timer=0;
 wire shift=mods[1]|mods[5];
 wire [7:0] outb=ascii(key, shift, caps);
 wire [7:0] repb=ascii(last_key, shift, caps);
 assign uart_tx=tx_bits==0 ? 1'b1 : tx_shift[0];
 always @(posedge clk25) begin
  if(rx_valid) begin
   if(status_next) begin
    caps<=rx_byte[1]; // bit 1 is Caps Lock in the CH9350 indicator byte
    status_next<=0;
   end else if(fr==0) begin
    if(rx_byte==8'h57) fr<=1;
   end else if(fr==1) begin
    if(rx_byte==8'hab) fr<=2; else fr<=(rx_byte==8'h57);
   end else if(fr==2) begin
    fi<=0;
    if(rx_byte==8'h01) fr<=2'd3;
    else begin fr<=0; status_next<=(rx_byte==8'h80); end
   end else begin
    if(fi==0) mods<=rx_byte;
    if(fi==2) key<=rx_byte;
    if(fi==7) begin
     fr<=0;
     if(key!=0 && key!=last_key && outb!=0 && !pend_valid) begin
      pend<=outb; pend_valid<=1; last_key<=key; repeat_timer<=REPEAT_DELAY-1;
     end
     if(key==0) begin last_key<=0; repeat_timer<=0; end
    end else fi<=fi+1;
   end
  end else if(last_key!=0 && repb!=0) begin
   if(repeat_timer!=0) repeat_timer<=repeat_timer-1;
   else if(!pend_valid) begin pend<=repb; pend_valid<=1; repeat_timer<=REPEAT_PERIOD-1; end
  end
  if(tx_bits==0 && pend_valid) begin
   tx_shift<={1'b1,pend,1'b0}; tx_bits<=10; tx_timer<=BIT_TICKS-1; pend_valid<=0;
  end else if(tx_bits!=0) begin
   if(tx_timer!=0) tx_timer<=tx_timer-1;
   else begin tx_shift<={1'b1,tx_shift[9:1]}; tx_bits<=tx_bits-1; tx_timer<=BIT_TICKS-1; end
  end
 end
endmodule
