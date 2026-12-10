// CH9350L V2.3+, host state 2, 115200 8N1 -> JMR ASIC key UART.
// Pin straps select USB host; this logic consumes reports, never USB signalling.
module keyboard_bridge #(
 parameter integer BIT_TICKS=217,
 parameter integer FRAME_TIMEOUT=50000,
 parameter integer REPEAT_DELAY=12500000,
 parameter integer REPEAT_PERIOD=833333,
 parameter integer DISCONNECT_TICKS=8750000
)(input wire clk25, reset_n, host_rx, host_status_n, output wire uart_tx);
 reg [2:0] rx_sync=3'b111, status_sync=3'b111;
 always @(posedge clk25) begin rx_sync<={rx_sync[1:0],host_rx}; status_sync<={status_sync[1:0],host_status_n}; end
 reg [8:0] rx_timer; reg [3:0] rx_bit; reg [1:0] rx_state;
 reg [7:0] rx_shift, rx_byte; reg rx_valid, rx_error;
 always @(posedge clk25) begin
  rx_valid<=0;rx_error<=0;
  if(!reset_n) begin rx_state<=0;rx_timer<=0;rx_bit<=0;rx_shift<=0;rx_byte<=0;end
  else case(rx_state)
   0:if(!rx_sync[2]) begin rx_timer<=BIT_TICKS/2-1;rx_state<=1;end
   1:if(rx_timer!=0) rx_timer<=rx_timer-1; else if(!rx_sync[2]) begin rx_timer<=BIT_TICKS-1;rx_bit<=0;rx_state<=2;end else rx_state<=0;
   2:if(rx_timer!=0) rx_timer<=rx_timer-1;else begin rx_shift[rx_bit]<=rx_sync[2];rx_timer<=BIT_TICKS-1;if(rx_bit==7)rx_state<=3;else rx_bit<=rx_bit+1;end
   3:if(rx_timer!=0)rx_timer<=rx_timer-1;else begin rx_state<=0;if(rx_sync[2])begin rx_byte<=rx_shift;rx_valid<=1;end else rx_error<=1;end
  endcase
 end
 // Fixed state-2 frame: 57 AB 01, modifiers, reserved, six usage bytes.
 reg [1:0] frame_state;reg [3:0] frame_index,frame_length;reg keyboard_frame;
 reg [15:0] frame_age;reg [63:0] report_shift,report;reg report_valid;
 always @(posedge clk25) begin
  report_valid<=0;
  if(!reset_n)begin frame_state<=0;frame_age<=0;frame_index<=0;frame_length<=0;keyboard_frame<=0;report_shift<=0;report<=0;end
  else begin
   if(frame_state!=0)begin if(frame_age==FRAME_TIMEOUT-1)begin frame_state<=0;frame_age<=0;end else frame_age<=frame_age+1;end
   if(rx_error)frame_state<=0;
   if(rx_valid)begin
    frame_age<=0;
    case(frame_state)
     0:if(rx_byte==8'h57)frame_state<=1;
     1:if(rx_byte==8'hab)frame_state<=2;else if(rx_byte!=8'h57)frame_state<=0;
     2:begin
      frame_index<=0;keyboard_frame<=rx_byte==1;
      case(rx_byte)
       1:begin frame_length<=8;frame_state<=3;end
       2:begin frame_length<=4;frame_state<=3;end // discard mouse report as a whole
       4:begin frame_length<=7;frame_state<=3;end
       8'h80:begin frame_length<=1;frame_state<=3;end
       default:frame_state<=0; // version request 87 has no payload
      endcase
     end
     3:begin
      report_shift[frame_index*8+:8]<=rx_byte;
      if(frame_index+4'd1==frame_length)begin
       frame_state<=0;
       if(keyboard_frame)begin report<={rx_byte,report_shift[55:0]};report_valid<=1;end
      end else frame_index<=frame_index+1;
     end
    endcase
   end
  end
 end
 function automatic [7:0] ascii(input [7:0] key,modifiers,input caps,num);
  reg shift,ctrl; begin
   shift=modifiers[1]|modifiers[5];ctrl=modifiers[0]|modifiers[4];ascii=0;
   if(!(modifiers[2]|modifiers[3]|modifiers[6]|modifiers[7]))begin // no Alt/GUI byte injection
    if(key>=4 && key<=29) ascii=ctrl ? key-3 : ((shift^caps)?8'd65:8'd97)+key-4;
    else if(!ctrl)case(key)
     30:ascii=shift?"!":"1";31:ascii=shift?"@":"2";32:ascii=shift?"#":"3";
     33:ascii=shift?"$":"4";34:ascii=shift?"%":"5";35:ascii=shift?"^":"6";
     36:ascii=shift?"&":"7";37:ascii=shift?"*":"8";38:ascii=shift?"(":"9";39:ascii=shift?")":"0";
     40:ascii=13;41:ascii=27;42:ascii=8;43:ascii=9;44:ascii=32;
     45:ascii=shift?"_":"-";46:ascii=shift?"+":"=";47:ascii=shift?"{":"[";
     48:ascii=shift?"}":"]";49:ascii=shift?"|":8'h5c;50:ascii=shift?"~":"#";
     51:ascii=shift?":":";";52:ascii=shift?8'h22:8'h27;53:ascii=shift?"~":"`";
     54:ascii=shift?"<":",";55:ascii=shift?">":".";56:ascii=shift?"?":"/";
     76:ascii=127;79:ascii=8'h12;80:ascii=8'h11;81:ascii=8'h14;82:ascii=8'h13;
     84:ascii="/";85:ascii="*";86:ascii="-";87:ascii="+";88:ascii=13;
     89,90,91,92,93,94,95,96,97:if(num)ascii="1"+key-89;
     98:if(num)ascii="0";99:if(num)ascii=".";
     default:ascii=0;
    endcase
   end
   if(ascii==8'h1e)ascii=0; // reserved host command lead must never reach ASIC
  end endfunction
 reg [47:0] previous,keys;reg [7:0] modifiers;reg caps_lock,num_lock;
 reg [2:0] scan;reg processing;
 reg [7:0] repeat_key;reg [23:0] repeat_timer,disconnect_timer;
 reg [7:0] emit_byte;reg emit_valid;
 integer i,j;reg invalid_report,new_caps,new_num,repeat_present,seen;
 reg [7:0] key_work;
 wire [7:0] selected_key=processing ? keys[scan*8+:8] : repeat_key;
 wire [7:0] byte_work=ascii(selected_key,modifiers,caps_lock,num_lock);
 always @*begin
  invalid_report=report[15:8]!=0;new_caps=0;new_num=0;repeat_present=0;
  for(integer a=0;a<6;a=a+1)begin
   if(report[18+a*8+:6]==0 && report[16+a*8+:2]!=0)invalid_report=1;
   if(report[16+a*8+:8]==57)new_caps=1;
   if(report[16+a*8+:8]==83)new_num=1;
   if(report[16+a*8+:8]==repeat_key)repeat_present=1;
  end
  for(integer a=0;a<6;a=a+1)begin
   if(previous[a*8+:8]==57)new_caps=0;
   if(previous[a*8+:8]==83)new_num=0;
  end
 end
 always @(posedge clk25)begin
  emit_valid<=0;
  if(!reset_n)begin previous<=0;keys<=0;modifiers<=0;caps_lock<=0;num_lock<=1;scan<=0;processing<=0;repeat_key<=0;repeat_timer<=0;disconnect_timer<=0;emit_byte<=0;end
  else begin
   if(!status_sync[2] || report_valid)disconnect_timer<=0;else if(disconnect_timer<DISCONNECT_TICKS)disconnect_timer<=disconnect_timer+1;
   if(disconnect_timer>=DISCONNECT_TICKS-1 && !report_valid)begin previous<=0;repeat_key<=0;processing<=0;caps_lock<=0;num_lock<=1;end
   else if(report_valid)begin
    if(invalid_report)begin repeat_key<=0;processing<=0;end
    else begin
     keys<=report[63:16];modifiers<=report[7:0];scan<=0;processing<=1;
     if(new_caps)caps_lock<=~caps_lock;
     if(new_num)num_lock<=~num_lock;
     if(!repeat_present)repeat_key<=0;
    end
   end else if(processing)begin
    key_work=keys[scan*8+:8];seen=0;
    for(i=0;i<6;i=i+1)if(previous[i*8+:8]==key_work)seen=1;
    // Suppress duplicate usages in malformed reports.
    for(j=0;j<6;j=j+1)if(j<scan && keys[j*8+:8]==key_work)seen=1;
    if(!seen && byte_work!=0)begin emit_byte<=byte_work;emit_valid<=1;repeat_key<=key_work;repeat_timer<=REPEAT_DELAY-1;end
    if(scan==5)begin previous<=keys;processing<=0;end else scan<=scan+1;
   end else if(repeat_key!=0)begin
    if(repeat_timer!=0)repeat_timer<=repeat_timer-1;
    else begin repeat_timer<=REPEAT_PERIOD-1;if(byte_work!=0)begin emit_byte<=byte_work;emit_valid<=1;end end
   end
  end
 end
 // 32-byte queue handles complete six-key report bursts without dropping bytes.
 reg [7:0] fifo[0:31];reg [4:0] wr,rd;reg [5:0] count;
 reg [9:0] tx_shift;reg [3:0] tx_bits;reg [8:0] tx_timer;
 wire pop=(tx_bits==0 && count!=0);
 wire push=emit_valid && emit_byte!=8'h1e && (count<32 || pop);
 assign uart_tx=tx_bits==0?1'b1:tx_shift[0];
 always @(posedge clk25)begin
  if(!reset_n)begin wr<=0;rd<=0;count<=0;tx_bits<=0;tx_timer<=0;tx_shift<=10'h3ff;end
  else begin
   if(push)begin fifo[wr]<=emit_byte;wr<=wr+1;end
   if(pop)begin tx_shift<={1'b1,fifo[rd],1'b0};rd<=rd+1;tx_bits<=10;tx_timer<=BIT_TICKS-1;end
   else if(tx_bits!=0)begin if(tx_timer!=0)tx_timer<=tx_timer-1;else begin tx_shift<={1'b1,tx_shift[9:1]};tx_bits<=tx_bits-1;tx_timer<=BIT_TICKS-1;end end
   case({push,pop})2'b10:count<=count+1;2'b01:count<=count-1;default:count<=count;endcase
  end
 end
endmodule
