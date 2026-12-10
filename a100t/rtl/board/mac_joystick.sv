// Adapter for the existing BASIC NULLLAB 0x5A reader. No guest RAM writes.
module mac_joystick #(parameter integer CLK_HZ=32500000,
 parameter integer REPORT_CYCLES=CLK_HZ/100, STALE_CYCLES=CLK_HZ/2)
 (input wire clk,reset,inout wire scl,sda,output reg [24:0] mouse,
 output reg present,output reg fault);
 wire en,we;wire [15:0] addr;wire [7:0] data;
 reg [7:0] x,y,button;
 reg [31:0] age,pace;reg [4:0] recovery;
 wire reader_reset=reset || recovery!=0;
 jmr_joystick_engine #(.CLK_HZ(CLK_HZ)) reader(.clk(clk),.rst_n(!reader_reset),
 .scl(scl),.sda(sda),.mem_en(en),.mem_we(we),.mem_addr(addr),.mem_wdata(data),.mem_gnt(1'b1));
 function automatic signed [7:0] velocity(input [7:0] v);
 integer d;begin d=$signed({1'b0,v})-128;
 if(d>16)velocity=8'((d-16)/16+1);
 else if(d< -16)velocity=8'((d+16)/16-1);else velocity=0;end endfunction
 wire signed [7:0] dx=present?velocity(x):0;
 wire signed [7:0] dy=present?-velocity(y):0; // PS/2 positive Y is up
 // Same NULLLAB button reduction as the existing BASIC board reference.
 wire down=present && button!=8'd8 && button!=8'hff;
 always @(posedge clk)begin
  if(reset)begin mouse<=0;present<=0;fault<=0;x<=128;y<=128;button<=8;age<=0;pace<=0;recovery<=0;end
  else begin
   if(recovery!=0)recovery<=recovery-1'b1;
   if(age<STALE_CYCLES)age<=age+1;
   else begin present<=0;fault<=1;age<=0;recovery<=31;end
   if(en && we)case(addr)
    16'hb4d7:x<=data;
    16'hb4d8:y<=data;
    16'hb4d9:button<=data; // button A: click/hold; stick controls motion
    16'hb4de:begin present<=data[0];age<=0;if(!data[0])fault<=1;end
    default:;
   endcase
   if(pace==REPORT_CYCLES-1)begin
    pace<=0;
    mouse<={~mouse[24],dy,dx,2'b00,dy[7],dx[7],1'b1,2'b00,down};
   end else pace<=pace+1;
  end
 end
endmodule
