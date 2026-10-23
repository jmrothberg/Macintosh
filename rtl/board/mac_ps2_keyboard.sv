// Nexys PIC24 USB keyboard -> set-2 PS/2 -> acknowledged Macintosh key stream.
// Framing follows BASIC rtl/phys/ps2_rx.sv; rewritten to validate odd parity
// and stop, time out broken frames and queue events while the Mac is busy.
module mac_ps2_keyboard #(parameter integer CLK_HZ=32500000,FIFO_BITS=6)(
 input wire clk,reset,ps2_clk,ps2_data,key_ready,
 output wire key_valid,output wire [9:0] key_event,output reg fault);
 (* ASYNC_REG="TRUE" *) reg [2:0] csync=7,dsync=7;
 reg [3:0] bits;
 reg [8:0] frame;
 reg [31:0] timeout_count;
 reg [7:0] byte_data;
 reg byte_valid;
 wire falling=csync[2] && !csync[1];
 reg extended,released;
 reg [2:0] pause_left;
 reg [9:0] fifo[0:(1<<FIFO_BITS)-1];
 reg [FIFO_BITS:0] wp,rp;
 wire full=(wp[FIFO_BITS]!=rp[FIFO_BITS]) && (wp[FIFO_BITS-1:0]==rp[FIFO_BITS-1:0]);
 assign key_valid=wp!=rp;
 assign key_event=fifo[rp[FIFO_BITS-1:0]];
 always @(posedge clk)begin
  if(reset)begin csync<=7;dsync<=7;bits<=0;frame<=0;timeout_count<=0;byte_data<=0;byte_valid<=0;
   extended<=0;released<=0;pause_left<=0;wp<=0;rp<=0;fault<=0;end
  else begin
   csync<={csync[1:0],ps2_clk};dsync<={dsync[1:0],ps2_data};byte_valid<=0;
   if(bits!=0)begin
    if(timeout_count>=CLK_HZ/100)begin bits<=0;timeout_count<=0;fault<=1;extended<=0;released<=0;end
    else timeout_count<=timeout_count+1'b1;
   end
   if(falling)begin
    timeout_count<=0;
    if(bits==0)begin if(!dsync[2])bits<=1;end
    else if(bits<10)begin frame[bits-1'b1]<=dsync[2];bits<=bits+1'b1;end
    else begin
     bits<=0;
     if(dsync[2] && (^frame))begin byte_data<=frame[7:0];byte_valid<=1;end
     else begin fault<=1;extended<=0;released<=0;pause_left<=0;end
    end
   end
   if(key_valid && key_ready)rp<=rp+1'b1;
   if(byte_valid)begin
    if(pause_left!=0)pause_left<=pause_left-1'b1;
    else if(byte_data==8'he1)begin pause_left<=7;extended<=0;released<=0;end
    else if(byte_data==8'he0)extended<=1;
    else if(byte_data==8'hf0)released<=1;
    else begin
     // Ignore keyboard BAT/ACK/resend and PrintScreen's fake shift bytes.
     if(byte_data!=8'haa && byte_data!=8'hfa && byte_data!=8'hfe && !(extended && byte_data==8'h12))begin
      if(!full || (key_valid && key_ready))begin
       fifo[wp[FIFO_BITS-1:0]]<={!released,extended,byte_data};wp<=wp+1'b1;
      end else fault<=1; // visible sticky overflow; reset keyboard/system to recover
     end
     extended<=0;released<=0;
    end
   end
  end
 end
endmodule
