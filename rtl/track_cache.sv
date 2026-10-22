// One 8 KiB track buffer. Standalone SDHC SPI; raw 400KiB image at LBA 0.
// No CPU memory or host file callbacks. Out-of-range tracks never become ready.
module track_cache(input clk,reset,input [6:0] track,input [21:0] addr,
 output reg [7:0] data, output ready, output [7:0] status,
 output reg [31:0] fills, output sd_sck,sd_mosi,sd_cs_n,input sd_miso);
 reg [7:0] bytes[0:8191];
 reg [6:0] loaded_track;
 reg valid;
 reg [9:0] base_sector;
 reg [3:0] sectors,sector;
 reg [7:0] cmd;
 reg [31:0] lba;
 wire done,we; wire [8:0] ba; wire [7:0] bd;
 reg [2:0] state;
 assign ready=valid && loaded_track==track && track<80;
 wire [21:0] offset=addr-{3'b0,base_sector,9'b0};
 always @(posedge clk) data<=ready && offset<8192 ? bytes[offset[12:0]] : 8'hff;
 function automatic [9:0] track_base(input [6:0] t);
  if(t<16) track_base=t*12;
  else if(t<32) track_base=192+(t-16)*11;
  else if(t<48) track_base=368+(t-32)*10;
  else if(t<64) track_base=528+(t-48)*9;
  else track_base=672+(t-64)*8;
 endfunction
 sd_spi_master #(.CLK_HZ(32500000),.INIT_DIV(31),.RUN_DIV(3)) sd(
 .clk(clk),.rst_n(!reset),.cmd(cmd),.lba(lba),.status(status),.ack_done(done),
 .spi_sck(sd_sck),.spi_mosi(sd_mosi),.spi_cs_n(sd_cs_n),.spi_miso(sd_miso),
 .buf_addr(ba),.buf_wdata(bd),.buf_rdata(8'hff),.buf_we(we));
 always @(posedge clk) begin
  if(reset) begin state<=0;valid<=0;cmd<=0;loaded_track<=0;base_sector<=0;sector<=0;sectors<=0;lba<=0;fills<=0;end
  else begin
   cmd<=0;
   if(we && state==4) bytes[{sector,ba}]<=bd;
   case(state)
    0:begin cmd<=1;state<=1;end
    1:if(done) state<=status[2]?5:2;
    2:if(!ready && track<80) begin
      valid<=0;loaded_track<=track;base_sector<=track_base(track);
      lba<={22'b0,track_base(track)};sector<=0;sectors<=12-(track>>4);state<=3;
    end
    3:begin cmd<=2;state<=4;end
    4:if(done) begin
      if(status[2]) state<=5;
      else if(loaded_track!=track) state<=2;
      else if(sector+1==sectors) begin valid<=1;fills<=fills+1;state<=2;end
      else begin sector<=sector+1;lba<=lba+1;state<=3;end
    end
    5:begin valid<=0;end // fail closed until explicit reset; never publish partial data
    default:state<=0;
   endcase
  end
 end
endmodule
