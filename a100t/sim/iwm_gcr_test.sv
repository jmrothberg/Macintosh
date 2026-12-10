// Exercise both IWM drives with the board's four-phase memory schedule.
module iwm_gcr_test(input clk,reset,sd_miso,output sd_sck,sd_mosi,sd_cs_n,
 input selectIWM,input [3:0] cpuAddrRegHi,input SEL,
 input [1:0] media_cmd,input media_drive,input [5:0] media_index,
 output media_ready,media_done,output [7:0] status,output cache_ready,
 output [1:0] motor,output selected,output [31:0] fills,
 output sector_valid,reject,output [21:0] sector_addr,input [8:0] buf_addr,output [7:0] buf_data);
 reg [5:0] phase;
 always @(posedge clk) if(reset)phase<=0;else phase<=phase+1;
 wire cep=phase[1:0]==3,cen=phase[1:0]==1;
 wire ack0=phase[5:2]==2,ack1=phase[5:2]==6;
 wire [21:0] addr0,addr1;wire [6:0] track0,track1;wire [7:0] data;
 reg active;
 always @(posedge clk) if(reset)active<=0;else active<=selected;
 wire [7:0] busdata=ack0 ? (active ? 8'hff : data) : ack1 ? (active ? data : 8'hff) : 8'h55;
 wire [1:0] ro;
 track_cache #(.FAT32_CARD(1),.MULTIDISK(1)) cache(.clk(clk),.reset(reset),.track(active?track1:track0),.drive(active),.addr(active?addr1:addr0),
 .wr_drive(1'b0),.wr_addr(22'd0),.wr_data(16'd0),.wr_req(1'b0),.wr_ack(),.writes(),.write_error(),
 .media_cmd(media_cmd),.media_drive(media_drive),.media_index(media_index),.media_ready(media_ready),.media_done(media_done),.image_readonly(ro),
 .catalog_index(6'd0),.catalog_label_index(6'd0),.catalog_name(),.catalog_count(),.catalog_overflow(),.catalog_mounted(),.catalog_label(),.catalog_label_length(),
 .data(data),.ready(cache_ready),.status(status),.fills(fills),.sd_sck(sd_sck),.sd_mosi(sd_mosi),.sd_cs_n(sd_cs_n),.sd_miso(sd_miso));
 iwm disk(.clk(clk),.cep(cep),.cen(cen),.cen16(phase[0]),.turbo(1'b0),._reset(!reset),
 .cache_ready(cache_ready&&!active),.cache_ready_ext(cache_ready&&active),.cache_track(track0),.cache_track_ext(track1),.cache_drive(selected),
 .selectIWM(selectIWM),.cpuAddrRegHi(cpuAddrRegHi),.SEL(SEL),.driveSel(1'b1),._cpuRW(1'b1),._cpuLDS(1'b0),.dataIn(16'd0),.dataOut(),
 .insertDisk(2'b11),.diskEject(),.img800k(2'b00),.drive800k(1'b0),.mediaSides(2'b00),.disk_pwm(9'd101),.diskMotor(motor),.diskAct(),
 .dskReadAddrInt(addr0),.dskReadAddrExt(addr1),.dskReadAckInt(ack0),.dskReadAckExt(ack1),.dskReadData(busdata),
 .writeProtect(ro),.dskWriteAddrInt(),.dskWriteDataInt(),.dskWriteReqInt(),.dskWriteAckInt(1'b0),
 .dskWriteAddrExt(),.dskWriteDataExt(),.dskWriteReqExt(),.dskWriteAckExt(1'b0),
 .dcd_sd_lba(),.dcd_sd_rd(),.dcd_sd_wr(),.dcd_sd_ack(1'b0),.dcd_sd_buff_addr(7'd0),.dcd_sd_buff_dout(16'd0),.dcd_sd_buff_din(),.dcd_sd_buff_wr(1'b0),
 .dcd_img_mounted(1'b0),.dcd_img_size(64'd0),.dcd_img_readonly(1'b1),.dskCommitDoneInt(),.dskCommitAddrInt(),.dskCommitDoneExt(),.dskCommitAddrExt());
 floppy_track_decoder verify(.clk(clk),.ready(cen&&disk.newByteReady),.rst(reset||!cache_ready),.side(1'b0),.sides(1'b0),.track(active?track1:track0),.idata(disk.readData),.sector_valid(sector_valid),.sector(),.addr(sector_addr),.reject(reject),.amark(),.amark_sector(),.fmt_mark(),.fmt_ds(),.buf_addr(buf_addr),.buf_data(buf_data));
endmodule
