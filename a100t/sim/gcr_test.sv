module gcr_test(input clk,reset,sd_miso,output sd_sck,sd_mosi,sd_cs_n,
 output sector_valid,reject,output [21:0] sector_addr,input [8:0] buf_addr,output [7:0] buf_data);
 reg [5:0] phase;
 always @(posedge clk) if(reset)phase<=0;else phase<=phase+1;
 wire cep=phase[1:0]==3,cen=phase[1:0]==1;
 wire ack=phase[5:2]==2;
 wire [21:0] disk_addr;wire [7:0] data,raw;wire ready,newbyte;wire [6:0] track;
 track_cache cache(.clk(clk),.reset(reset),.track(track),.addr(disk_addr),.wr_drive(1'b0),.wr_addr(22'd0),.wr_data(16'd0),.wr_req(1'b0),.wr_ack(),.writes(),.write_error(),.data(data),.ready(ready),.status(),.fills(),.sd_sck(sd_sck),.sd_mosi(sd_mosi),.sd_cs_n(sd_cs_n),.sd_miso(sd_miso));
 floppy drive(.clk(clk),.cep(cep),.cen(cen),._reset(!reset),.cache_ready(ready),.cache_track(track),
 .ca0(1'b0),.ca1(1'b0),.ca2(1'b1),.SEL(1'b0),.lstrb(1'b0),._enable(1'b0),.writeData(8'd0),.readData(raw),
 .advanceDriveHead(1'b1),.newByteReady(newbyte),.insertDisk(ready),.img800k(1'b0),.drive800k(1'b0),.mediaSides(1'b0),.disk_pwm(9'd101),
 .diskEject(),.motor(),.act(),.dskReadAddr(disk_addr),.dskReadAck(ack),.dskReadData(data),.writeReq(1'b0),.writeProtect(1'b1),.writeBusy(),.writeUnderrun(),.writeMode(1'b0),.dskWriteAddr(),.dskWriteData(),.dskWriteReq(),.dskWriteAck(1'b0),.dskCommitDone(),.dskCommitAddr());
 floppy_track_decoder verify(.clk(clk),.ready(cen&&newbyte),.rst(reset||!ready),.side(1'b0),.sides(1'b0),.track(track),.idata(raw),.sector_valid(sector_valid),.sector(),.addr(sector_addr),.reject(reject),.amark(),.amark_sector(),.fmt_mark(),.fmt_ds(),.buf_addr(buf_addr),.buf_data(buf_data));
endmodule
