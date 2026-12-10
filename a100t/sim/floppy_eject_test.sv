module floppy_eject_test(input clk,reset,source_next,write_req,eject_strobe,insert_disk,
 input [7:0] source_data,input write_ack,
 output [21:0] source_addr,write_addr,output [15:0] write_data,
 output write_request,write_busy,commit_busy,commit_done,ejected);
 reg [1:0] phase;
 always @(posedge clk) if(reset)phase<=0;else phase<=phase+1;
 wire [7:0] encoded;
 floppy_track_encoder source(.clk(clk),.rst(reset),.ready(source_next),.side(1'b0),.sides(1'b0),.track(7'd0),
 .addr(source_addr),.idata(source_data),.odata(encoded),.wr_byte(1'b0),.wr_mark(1'b0),.wr_mark_sector(4'd0),.wr_end(1'b0));
 floppy drive(.clk(clk),.cep(phase==3),.cen(phase==1),._reset(!reset),.cache_ready(1'b0),.cache_track(),
 .ca0(1'b1),.ca1(1'b1),.ca2(1'b1),.SEL(1'b0),.lstrb(eject_strobe),._enable(1'b0),.writeData(encoded),.readData(),
 .advanceDriveHead(1'b0),.newByteReady(),.insertDisk(insert_disk),.img800k(1'b0),.drive800k(1'b0),.mediaSides(1'b0),.disk_pwm(9'd101),
 .diskEject(ejected),.motor(),.act(),.dskReadAddr(),.dskReadAck(1'b0),.dskReadData(8'd0),
 .writeReq(write_req),.writeProtect(1'b0),.writeBusy(write_busy),.writeUnderrun(),.writeMode(1'b1),
 .dskWriteAddr(write_addr),.dskWriteData(write_data),.dskWriteReq(write_request),.dskWriteAck(write_ack),
 .dskCommitBusy(commit_busy),.dskCommitDone(commit_done),.dskCommitAddr());
endmodule
