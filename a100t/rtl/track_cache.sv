// One 8 KiB track buffer. SDHC SPI; raw image at LBA 0 or FAT32 BOOT.DSK.
// No CPU memory or host file callbacks. Out-of-range tracks never become ready.
module track_cache #(parameter bit FAT32_CARD=0, MULTIDISK=0, RAM512=0)(input clk,reset,input [6:0] track,input [21:0] addr,
 output reg [7:0] data, output ready, output [7:0] status,
 input [21:0] wr_addr,input [15:0] wr_data,input wr_req,output reg wr_ack,
 output reg [31:0] writes,output reg write_error,
 input drive, input wr_drive,
 input [1:0] media_cmd,input media_drive,input [5:0] media_index,
 output media_ready,output reg media_done,output [1:0] image_readonly,
 input [5:0] catalog_index,input [5:0] catalog_label_index,output [87:0] catalog_name,output [6:0] catalog_count,output catalog_overflow,output [1:0] catalog_mounted,output [215:0] catalog_label,output [4:0] catalog_label_length,output catalog_boot,
 // BOOT.DSK's catalog index, passed up for Disks > Restart with Write & Paint.
 output [5:0] startup_index,
 output reg [31:0] fills, output sd_sck,sd_mosi,sd_cs_n,input sd_miso);
 // 512K build keeps block RAM for the Mac memory and the VGA screen, so the track buffer uses lookup tables.
 (* ram_style=RAM512 ? "distributed" : "block" *) reg [7:0] bytes[0:8191];
 reg [15:0] write_buffer[0:255];
 reg write_seen,collecting,pending;
 reg [9:0] write_sector;
 reg [8:0] expected_word;
 wire [15:0] sd_write_word=write_buffer[ba[8:1]];
 wire [7:0] sd_write_byte=ba[0]?sd_write_word[7:0]:sd_write_word[15:8];
 wire active_drive=MULTIDISK ? drive : 1'b0;
 // A draining sector retains its writer even when the CPU selects another drive.
 wire active_write_drive=MULTIDISK ? wr_drive : 1'b0;
 reg loaded_drive,write_drive;
 reg [6:0] loaded_track;
 reg valid;
 reg [9:0] base_sector;
 reg [3:0] sectors,sector;
 reg [7:0] cmd;
 reg [31:0] lba;
 wire [7:0] sd_status;
 assign status=sd_status | (write_error ? 8'h04 : 8'h00);
 wire [1:0] image_mounted;
 wire done,we; wire [8:0] ba; wire [7:0] bd;
 reg [3:0] state;
 reg media_pending;
 reg [7:0] saved_media_cmd;
 reg [31:0] saved_media_lba;
 wire map_retry;
 reg [8:0] commit_byte;
 assign media_ready=MULTIDISK && state==2 && !media_pending && !collecting && !pending && !wr_req && !write_error;
 assign ready=valid && loaded_drive==active_drive && !write_error && loaded_track==track && track<80;
 wire [21:0] offset=addr-{3'b0,base_sector,9'b0};
 // Keep validity gating outside the BRAM output register; no asynchronous
 // peripheral state drives a RAM reset/enable pin.
 reg [7:0] read_byte;
 reg read_valid;
 always @(posedge clk) begin
  read_byte<=bytes[offset[12:0]];
  read_valid<=ready && offset<8192;
 end
 always @* data=read_valid ? read_byte : 8'hff;
 // One explicit write port, shared by refill and commit, permits BRAM inference.
 wire patch=state==8 && valid && write_drive==loaded_drive && write_sector>=base_sector && write_sector<base_sector+sectors;
 wire [9:0] patch_sector=write_sector-base_sector;
 wire [12:0] cache_write_addr=patch ? {patch_sector[3:0],commit_byte} : {sector,ba};
 wire [7:0] patch_data=commit_byte[0] ? write_buffer[commit_byte[8:1]][7:0] : write_buffer[commit_byte[8:1]][15:8];
 always @(posedge clk) if(!reset && (patch || (we && state==4)))
  bytes[cache_write_addr]<=patch ? patch_data : bd;
 function automatic [9:0] track_base(input [6:0] t);
  if(t<16) track_base=t*12;
  else if(t<32) track_base=192+(t-16)*11;
  else if(t<48) track_base=368+(t-32)*10;
  else if(t<64) track_base=528+(t-48)*9;
  else track_base=672+(t-64)*8;
 endfunction
 generate if(FAT32_CARD) begin : fat_card
 fat32_image #(.CLK_HZ(32500000),.INIT_DIV(31),.RUN_DIV(3),.RAM512(RAM512)) sd(
 .clk(clk),.rst_n(!reset),.cmd(cmd),.lba(lba),.status(sd_status),.ack_done(done),
 .spi_sck(sd_sck),.spi_mosi(sd_mosi),.spi_cs_n(sd_cs_n),.spi_miso(sd_miso),
 .buf_addr(ba),.buf_wdata(bd),.buf_rdata(sd_write_byte),.buf_we(we),
 .abort_map(collecting || pending || wr_req),.map_retry(map_retry),
 .catalog_mounted(catalog_mounted),.catalog_label_index(catalog_label_index),.catalog_label(catalog_label),.catalog_label_length(catalog_label_length),.catalog_boot(catalog_boot),.catalog_index(catalog_index),.catalog_name(catalog_name),.catalog_count(catalog_count),.catalog_overflow(catalog_overflow),.image_mounted(image_mounted),.image_readonly(image_readonly),.startup_index(startup_index));
 end else begin : raw_card
 assign map_retry=0;assign startup_index=0;
 assign image_mounted=2'b01;assign image_readonly=0;assign catalog_mounted=0;assign catalog_label=0;assign catalog_label_length=0;assign catalog_boot=0;assign catalog_name=0;assign catalog_count=0;assign catalog_overflow=0;
 sd_spi_master #(.CLK_HZ(32500000),.INIT_DIV(31),.RUN_DIV(3)) sd(
 .clk(clk),.rst_n(!reset),.cmd(cmd),.lba(lba),.status(sd_status),.ack_done(done),
 .spi_sck(sd_sck),.spi_mosi(sd_mosi),.spi_cs_n(sd_cs_n),.spi_miso(sd_miso),
 .buf_addr(ba),.buf_wdata(bd),.buf_rdata(sd_write_byte),.buf_we(we));
 end endgenerate
 always @(posedge clk) begin
  if(reset) begin media_pending<=0;saved_media_cmd<=0;saved_media_lba<=0;loaded_drive<=0;write_drive<=0;media_done<=0;state<=0;valid<=0;cmd<=0;loaded_track<=0;base_sector<=0;sector<=0;sectors<=0;lba<=0;fills<=0;write_seen<=0;collecting<=0;pending<=0;wr_ack<=0;writes<=0;write_error<=0;expected_word<=0;write_sector<=0;commit_byte<=0;end
  else begin
   cmd<=0;wr_ack<=0;media_done<=0;
   if(!wr_req) write_seen<=0;
   // Drain one checksum-validated GCR sector. Last-word ACK waits for SD commit.
   if(wr_req && !write_seen && !pending && !write_error) begin
    if(wr_addr[0] || wr_addr>=409600 || wr_addr[8:1]!=expected_word[7:0] ||
       (collecting && (wr_addr[18:9]!=write_sector || write_drive!=active_write_drive))) begin write_error<=1;valid<=0;end
    else begin
     write_buffer[wr_addr[8:1]]<=wr_data;write_seen<=1;collecting<=1;
     if(!collecting) begin write_sector<=wr_addr[18:9];write_drive<=active_write_drive;end
     if(wr_addr[8:1]==255) begin pending<=1;expected_word<=0;end
     else begin wr_ack<=1;expected_word<=expected_word+1;end
    end
   end

   case(state)
    0:begin cmd<=1;state<=1;end
    1:if(done) state<=status[2]?5:2;
    2:if(pending) begin lba<={21'b0,write_drive,write_sector};state<=6;end
      else if(media_pending && !collecting && !wr_req) begin
       // A new guest write preempts a slow FAT walk. Retry only after its
       // last-word ACK; never strand the GCR committer behind a whole map.
       lba<=saved_media_lba;cmd<=saved_media_cmd;state<=9;
      end
      else if(media_ready && media_cmd!=0) begin
       // Mapping the other drive must not reset this drive's GCR stream.
       if(media_cmd==1 || loaded_drive==media_drive) valid<=0;
       lba<={21'b0,media_drive,4'b0,media_index};
       saved_media_lba<={21'b0,media_drive,4'b0,media_index};
       saved_media_cmd<=media_cmd==1 ? 1 : media_cmd==2 ? 4 : 5;
       media_pending<=1;
       cmd<=media_cmd==1 ? 1 : media_cmd==2 ? 4 : 5;state<=9;
      end
      else if(!collecting && !write_error && !ready && track<80 && image_mounted[active_drive]) begin
      valid<=0;loaded_drive<=active_drive;loaded_track<=track;base_sector<=track_base(track);
      lba<={21'b0,active_drive,track_base(track)};sector<=0;sectors<=12-(track>>4);state<=3;
    end
    3:begin cmd<=2;state<=4;end
    4:if(done) begin
      if(status[2]) state<=5;
      else if(collecting || pending || loaded_track!=track || loaded_drive!=active_drive) state<=2;
      else if(sector+1==sectors) begin valid<=1;fills<=fills+1;state<=2;end
      else begin sector<=sector+1;lba<=lba+1;state<=3;end
    end
    6:begin cmd<=3;state<=7;end
    7:if(done) begin
     if(status[2]) begin write_error<=1;state<=5;end
     else begin commit_byte<=0;state<=8;end
    end
    // Patch the already-loaded track after successful SD commit. Keeping the
    // read stream alive during writes avoids resetting the GCR encoder once
    // per sector. Last-word ACK follows the complete cache update.
    8:begin

     if(commit_byte==511) begin pending<=0;collecting<=0;wr_ack<=1;writes<=writes+1;state<=2;end
     else commit_byte<=commit_byte+1;
    end
    9:if(done) begin
     if(!map_retry) begin media_done<=1;media_pending<=0;end
     state<=2;
    end
    5:begin valid<=0;end // fail closed until explicit reset; never publish partial data
    default:state<=0;
   endcase
  end
 end
endmodule
