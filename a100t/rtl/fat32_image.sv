// JMR Macintosh: discover root .DSK files and map one 800-sector image.
// Command 1 scans/mounts BOOT.DSK; command 4 mounts catalogue index in lba.
// lba[10] chooses drive for commands 2/3/4; lba[9:0] is sector or catalog index.
// Caller must quiesce/eject the guest before command 4. Metadata stays read-only.
// Uses the BASIC computer's SD SPI controller, but is not its sequential
// BASIC text-file engine. Metadata is read-only; fragmented files are supported.
// One MBR partition (entry 0, FAT32 0B/0C), 512-byte sectors, root 8.3 name.
module fat32_image #(
 parameter int CLK_HZ=32500000, INIT_DIV=31, RUN_DIV=3, bit RAM512=0
)(input logic clk,rst_n,input logic [7:0] cmd,input logic [31:0] lba,
 output logic [7:0] status,output logic ack_done,
 output wire spi_sck,spi_mosi,spi_cs_n,input wire spi_miso,
 output wire [8:0] buf_addr,output wire [7:0] buf_wdata,
 input wire [7:0] buf_rdata,output wire buf_we,
 input wire abort_map,output logic map_retry,
 input wire [5:0] catalog_index,input wire [5:0] catalog_label_index,
 output wire [87:0] catalog_name,
 output logic [6:0] catalog_count,
 output logic catalog_overflow,output wire [1:0] image_mounted,output wire [1:0] image_readonly,
 output wire [1:0] catalog_mounted,output wire [215:0] catalog_label,output wire [4:0] catalog_label_length,
 output wire catalog_boot,
 // BOOT.DSK's place in the catalog. Disks > Restart with Write & Paint mounts it.
 output logic [5:0] startup_index);
 typedef enum logic [4:0] {IDLE,INIT_WAIT,READ_START,READ_WAIT,MBR,BPB,GEOMETRY,
 ROOT_READ,ROOT_SCAN,FAT_READ,FAT_PARSE,FILE_CHECK,FILE_MAP,FILE_NEXT,
 MAP_LOOKUP,IO_START,IO_WAIT,FINISH,FAIL,REJECT,LABEL_START,LABEL_SEEK,LABEL_PARSE,LABEL_BAD,CANCEL} state_t;
 state_t state,after_read,after_fat;
 logic [7:0] physical_cmd,physical_status;
 logic [31:0] physical_lba;
 wire physical_done,physical_we;
 wire [8:0] physical_addr;
 wire [7:0] physical_data;
 logic [7:0] sector[0:511];
 // 512K build keeps block RAM for the Mac memory and the VGA screen, so the card map uses lookup tables.
 (* ram_style=RAM512 ? "distributed" : "block" *) logic [31:0] mapping[0:1823];
 logic [31:0] mapped_lba;
 logic map_drive;
 logic [1:0] drive_mounted;
 assign image_mounted=drive_mounted;
 logic [5:0] drive_index[0:1];
 assign catalog_mounted={drive_mounted[1] && drive_index[1]==catalog_label_index,drive_mounted[0] && drive_index[0]==catalog_label_index};
 logic [31:0] partition_start,partition_size,total_sectors,fat_size,fat_start,data_start,cluster_count;
 logic [15:0] reserved_count;
 logic [7:0] sectors_per_cluster,fat_count;
 logic [2:0] cluster_shift;
 logic [31:0] cluster,next_cluster;
 logic [31:0] root_seen[0:127];
 logic [31:0] file_seen[0:799];
 logic [7:0] roots;
 logic [9:0] file_clusters,check_index,map_index;
 logic [7:0] cluster_sector;
 logic [8:0] directory_offset;
 logic [7:0] request,cmd_prev;
 logic mounted,failed,found,file_readonly,directory_end;
 logic [31:0] first_cluster;
 logic [87:0] names[0:63];
 logic [215:0] labels[0:63];
 logic [4:0] label_lengths[0:63];
 logic [6:0] label_index;
 logic [1:0] label_skip;
 assign catalog_label=catalog_label_index<catalog_count ? labels[catalog_label_index] : 216'd0;
 assign catalog_label_length=catalog_label_index<catalog_count ? label_lengths[catalog_label_index] : 5'd0;
 logic [31:0] starts[0:63];
 logic readonly_flags[0:63];
 logic boot_flags[0:63];
 // copy_disks.py starts a boot-only game's 8.3 name with Z.
 assign catalog_boot=catalog_label_index<catalog_count && boot_flags[catalog_label_index];
 logic [1:0] drive_readonly;
 assign image_readonly=drive_readonly & drive_mounted;
 assign catalog_name = catalog_index < catalog_count ? names[catalog_index] : 88'd0;
 wire [87:0] entry_name={sector[directory_offset],sector[directory_offset+1],sector[directory_offset+2],
 sector[directory_offset+3],sector[directory_offset+4],sector[directory_offset+5],sector[directory_offset+6],
 sector[directory_offset+7],sector[directory_offset+8],sector[directory_offset+9],sector[directory_offset+10]};
 wire image_entry = !directory_end && sector[directory_offset]!=0 && sector[directory_offset]!=8'he5 &&
 (sector[directory_offset+11]&8'h18)==0 && entry_name[23:0]==24'h44534b && le32(directory_offset+28)==409600;
 wire [63:0] overhead={48'd0,reserved_count}+({56'd0,fat_count}*{32'd0,fat_size});
 wire [63:0] volume_clusters=({32'd0,total_sectors}-overhead)>>cluster_shift;
 wire [63:0] partition_end={32'd0,partition_start}+{32'd0,partition_size};
 function automatic [15:0] le16(input integer a);
  le16={sector[a+1],sector[a]};
 endfunction
 function automatic [31:0] le32(input integer a);
  le32={sector[a+3],sector[a+2],sector[a+1],sector[a]};
 endfunction
 function automatic logic valid_cluster(input [31:0] c);
  valid_cluster=c>=2 && c<cluster_count+2 && c<32'h0ffffff0;
 endfunction
 function automatic [31:0] cluster_lba(input [31:0] c);
  cluster_lba=data_start+(c-2)*sectors_per_cluster;
 endfunction
 wire name_match={sector[directory_offset],sector[directory_offset+1],sector[directory_offset+2],
 sector[directory_offset+3],sector[directory_offset+4],sector[directory_offset+5],sector[directory_offset+6],
 sector[directory_offset+7],sector[directory_offset+8],sector[directory_offset+9],sector[directory_offset+10]}==88'h424f4f542020202044534b;
 assign status={4'b0,mounted,failed,(state!=IDLE),1'b1};
 assign buf_addr=physical_addr;
 assign buf_wdata=physical_data;
 assign buf_we=physical_we && state==IO_WAIT;
 sd_spi_master #(.CLK_HZ(CLK_HZ),.INIT_DIV(INIT_DIV),.RUN_DIV(RUN_DIV)) sd(
 .clk(clk),.rst_n(rst_n),.cmd(physical_cmd),.lba(physical_lba),.status(physical_status),.ack_done(physical_done),
 .spi_sck(spi_sck),.spi_mosi(spi_mosi),.spi_miso(spi_miso),.spi_cs_n(spi_cs_n),
 .buf_addr(physical_addr),.buf_wdata(physical_data),.buf_rdata(buf_rdata),.buf_we(physical_we));
 always_ff @(posedge clk) begin
  // Synchronous map read gives a BRAM-compatible data path.
  if(lba[31:11]==0 && lba[9:0]<800) mapped_lba<=mapping[lba[10:0]];
  if(physical_we && state==READ_WAIT) sector[physical_addr]<=physical_data;
  if(!rst_n) begin
   map_retry<=0;state<=IDLE;label_index<=0;label_skip<=0;map_drive<=0;drive_mounted<=0;drive_readonly<=0;drive_index[0]<=0;drive_index[1]<=0;catalog_count<=0;catalog_overflow<=0;physical_cmd<=0;physical_lba<=0;ack_done<=0;
   mounted<=0;failed<=0;found<=0;directory_end<=0;file_readonly<=0;first_cluster<=0;cmd_prev<=0;request<=0;roots<=0;file_clusters<=0;map_index<=0;
   check_index<=0;cluster_sector<=0;directory_offset<=0;startup_index<=0;
   partition_start<=0;partition_size<=0;total_sectors<=0;fat_size<=0;fat_start<=0;data_start<=0;
   cluster_count<=0;reserved_count<=0;sectors_per_cluster<=0;cluster_shift<=0;fat_count<=0;cluster<=0;next_cluster<=0;
   after_read<=MBR;after_fat<=ROOT_READ;
  end else begin
   physical_cmd<=0;ack_done<=0;map_retry<=0;cmd_prev<=cmd;
   // Metadata is read-only. Yield an insertion walk at a safe SPI boundary
   // when a guest save arrives, retaining the other drive's completed map.
   if(request==4 && abort_map && (state==FILE_CHECK || state==FILE_MAP ||
      state==FILE_NEXT || state==FAT_READ || state==FAT_PARSE || state==READ_START)) state<=CANCEL;
   else case(state)
   IDLE:if(cmd!=0 && cmd_prev==0) begin
    request<=cmd;failed<=0;
    if(cmd==1) begin map_drive<=0;drive_mounted<=0;catalog_count<=0;catalog_overflow<=0;mounted<=0;failed<=0;found<=0;directory_end<=0;physical_cmd<=1;state<=INIT_WAIT;end
    else if(cmd==4 && mounted && lba[31:11]==0 && lba[9:0]<catalog_count &&
      (!drive_mounted[!lba[10]] || drive_index[!lba[10]]!=lba[5:0])) begin
     // Existing requests have completed before IDLE. The serialized state
     // machine blocks I/O until the selected drive mapping is complete.
     map_drive<=lba[10];drive_mounted[lba[10]]<=0;drive_index[lba[10]]<=lba[5:0];
     cluster<=starts[lba[5:0]];file_readonly<=readonly_flags[lba[5:0]];
     file_clusters<=0;map_index<=0;check_index<=0;state<=FILE_CHECK;
    end
    else if(cmd==5 && lba[31:11]==0) begin drive_mounted[lba[10]]<=0;state<=FINISH;end
    else if(cmd==4) state<=REJECT;
    else if(!mounted || lba[31:11]!=0 || lba[9:0]>=800 || !drive_mounted[lba[10]] || (cmd==3 && drive_readonly[lba[10]]) || (cmd!=2 && cmd!=3)) state<=FAIL;
    else state<=MAP_LOOKUP;
   end
   INIT_WAIT:if(physical_done) begin
    if(physical_status[2]) state<=FAIL;
    else begin physical_lba<=0;after_read<=MBR;state<=READ_START;end
   end
   READ_START:begin physical_cmd<=2;state<=READ_WAIT;end
   READ_WAIT:if(physical_done) state<=physical_status[2]?FAIL:
    (request==4 && abort_map ? CANCEL : after_read);
   MBR:begin
    if(le16(510)!=16'haa55 || (sector[450]!=8'h0b && sector[450]!=8'h0c) || le32(454)==0 || le32(458)==0) state<=FAIL;
    else begin partition_start<=le32(454);partition_size<=le32(458);physical_lba<=le32(454);after_read<=BPB;state<=READ_START;end
   end
   BPB:begin
    if(le16(510)!=16'haa55 || le16(11)!=512 || sector[13]==0 || sector[13]>128 ||
       (sector[13] & (sector[13]-1))!=0 || le16(14)==0 || (sector[16]!=1 && sector[16]!=2) ||
       le16(17)!=0 || le16(19)!=0 || le16(22)!=0 || le16(42)!=0 ||
       (le16(40)&16'h008f)!=0 || le32(36)==0 || le32(32)>partition_size || partition_end>64'h100000000) state<=FAIL;
    else begin
     case(sector[13])
      1:cluster_shift<=0;2:cluster_shift<=1;4:cluster_shift<=2;8:cluster_shift<=3;
      16:cluster_shift<=4;32:cluster_shift<=5;64:cluster_shift<=6;128:cluster_shift<=7;
     endcase
     sectors_per_cluster<=sector[13];reserved_count<=le16(14);fat_count<=sector[16];fat_size<=le32(36);
     total_sectors<=le32(32);cluster<=le32(44);state<=GEOMETRY;
    end
   end
   GEOMETRY:begin
    if(overhead>=total_sectors || (volume_clusters)<65525 ||
       (volume_clusters)>=32'h0fffffee ||
       ({32'd0,fat_size}*128)<(volume_clusters)+2 ||
       cluster<2 || cluster>=(volume_clusters)+2) state<=FAIL;
    else begin
     cluster_count<=32'(volume_clusters);
     fat_start<=partition_start+reserved_count;data_start<=partition_start+32'(overhead);
     roots<=1;root_seen[0]<=cluster;cluster_sector<=0;state<=ROOT_READ;
    end
   end
   ROOT_READ:begin physical_lba<=cluster_lba(cluster)+cluster_sector;after_read<=ROOT_SCAN;directory_offset<=0;state<=READ_START;end
   ROOT_SCAN:begin
    if(image_entry) begin
     if(catalog_count==64) catalog_overflow<=1;
     else begin
      names[catalog_count[5:0]]<=entry_name;label_lengths[catalog_count[5:0]]<=0;
      starts[catalog_count[5:0]]<={le16(directory_offset+20),le16(directory_offset+26)};
      readonly_flags[catalog_count[5:0]]<=sector[directory_offset+11][0];
      boot_flags[catalog_count[5:0]]<=entry_name[87:80]==8'h5A;
      catalog_count<=catalog_count+1;
     end
    end
    if(sector[directory_offset]==0) directory_end<=1;
    if(!directory_end && sector[directory_offset]!=0 && sector[directory_offset]!=8'he5 &&
       (sector[directory_offset+11]&8'h18)==0 && name_match) begin
     if(found || le32(directory_offset+28)!=409600 || catalog_count>=64) state<=FAIL;
     else begin
      first_cluster<={le16(directory_offset+20),le16(directory_offset+26)};
      found<=1;drive_index[0]<=catalog_count[5:0];startup_index<=catalog_count[5:0];file_readonly<=sector[directory_offset+11][0];
      directory_offset<=directory_offset+32;
      if(directory_offset==480) begin
       if(cluster_sector+1<sectors_per_cluster) begin cluster_sector<=cluster_sector+1;state<=ROOT_READ;end
       else begin after_fat<=ROOT_READ;state<=FAT_READ;end
      end
     end
    end else if(directory_offset<480 && !directory_end && sector[directory_offset]!=0) directory_offset<=directory_offset+32;
    else if(cluster_sector+1<sectors_per_cluster) begin cluster_sector<=cluster_sector+1;state<=ROOT_READ;end
    else begin after_fat<=ROOT_READ;state<=FAT_READ;end
   end
   FAT_READ:begin physical_lba<=fat_start+(cluster>>7);after_read<=FAT_PARSE;state<=READ_START;end
   FAT_PARSE:begin
    next_cluster<=le32((cluster & 127)*4)&32'h0fffffff;state<=FILE_NEXT;
   end
   LABEL_START:if(label_index>=catalog_count) begin
    cluster<=first_cluster;file_clusters<=0;map_index<=0;check_index<=0;state<=FILE_CHECK;
   end else begin cluster<=starts[label_index[5:0]];label_skip<=2;state<=LABEL_SEEK;end
   LABEL_SEEK:if(!valid_cluster(cluster)) state<=LABEL_BAD;
   else if(label_skip<sectors_per_cluster) begin
    physical_lba<=cluster_lba(cluster)+label_skip;after_read<=LABEL_PARSE;state<=READ_START;
   end else begin label_skip<=label_skip-sectors_per_cluster;after_fat<=LABEL_SEEK;state<=FAT_READ;end
   LABEL_PARSE:begin
    if(le16(0)==16'hd7d2 && sector[36]>0 && sector[36]<=27) begin
     label_lengths[label_index[5:0]]<=sector[36][4:0];
     for(integer n=0;n<27;n=n+1) labels[label_index[5:0]][215-n*8 -: 8]<=n<sector[36] ? sector[37+n] : 8'h20;
    end else label_lengths[label_index[5:0]]<=0;
    label_index<=label_index+1;state<=LABEL_START;
   end
   LABEL_BAD:begin label_lengths[label_index[5:0]]<=0;label_index<=label_index+1;state<=LABEL_START;end
   FILE_NEXT:if(after_fat==LABEL_SEEK) begin
    if(!valid_cluster(next_cluster))state<=LABEL_BAD;
    else begin cluster<=next_cluster;state<=LABEL_SEEK;end
   end else if(after_fat==ROOT_READ) begin
    if(next_cluster>=32'h0ffffff8) begin
     if(!found) state<=FAIL;
     else begin label_index<=0;state<=LABEL_START;end
    end
    else if(!valid_cluster(next_cluster) || roots==128) state<=FAIL;
    else begin
     // Root walks are bounded even on a corrupt cycle; no writes during mount.
     root_seen[roots]<=next_cluster;roots<=roots+1;cluster<=next_cluster;cluster_sector<=0;state<=ROOT_READ;
    end
   end else if(map_index==800) begin
    if(next_cluster<32'h0ffffff8) state<=request==4 ? REJECT : FAIL;
    else begin mounted<=1;drive_mounted[map_drive]<=1;drive_readonly[map_drive]<=file_readonly;state<=FINISH;end
   end else begin cluster<=next_cluster;check_index<=0;state<=FILE_CHECK;end
   FILE_CHECK:begin
    // Reject file cycles and overlap with every root cluster visited so far.
    if(!valid_cluster(cluster) || (check_index<roots && root_seen[check_index[6:0]]==cluster) ||
       (check_index<file_clusters && file_seen[check_index]==cluster)) state<=request==4 ? REJECT : FAIL;
    else if(check_index+1>=roots && check_index+1>=file_clusters) begin
     file_seen[file_clusters]<=cluster;file_clusters<=file_clusters+1;cluster_sector<=0;state<=FILE_MAP;
    end else check_index<=check_index+1;
   end
   FILE_MAP:begin
    mapping[{map_drive,map_index}]<=cluster_lba(cluster)+cluster_sector;map_index<=map_index+1;
    if(map_index==799 || cluster_sector+1==sectors_per_cluster) begin after_fat<=FILE_CHECK;state<=FAT_READ;end
    else cluster_sector<=cluster_sector+1;
   end
   MAP_LOOKUP:begin physical_lba<=mapped_lba;state<=IO_START;end
   IO_START:begin physical_cmd<=request;state<=IO_WAIT;end
   IO_WAIT:if(physical_done) state<=physical_status[2]?FAIL:FINISH;
   FINISH:begin ack_done<=1;state<=IDLE;end
   CANCEL:begin map_retry<=1;ack_done<=1;state<=IDLE;end
   REJECT:begin failed<=1;ack_done<=1;state<=IDLE;end
   FAIL:begin failed<=1;mounted<=0;drive_mounted<=0;ack_done<=1;state<=IDLE;end
   default:state<=FAIL;
   endcase
  end
 end
endmodule
