// Standalone 128K simulation integration. No MiSTer HPS or SDRAM.
module mac128_top #(parameter bit FAT32_CARD=0, KEY_STREAM=0, FPGA_MENU=FAT32_CARD, RAM512=0)(input clk_sys, input reset, input [24:0] ps2_mouse,
 input [10:0] ps2_key, input key_valid,output key_ready, input write_protect, input sd_miso, output sd_sck,sd_mosi,sd_cs_n,
 input [1:0] media_cmd,input media_drive,input [5:0] media_index,
 output media_ready,media_done,output [1:0] media_inserted,
 input [5:0] catalog_index,output [87:0] catalog_name,output [6:0] catalog_count,output catalog_overflow,output [1:0] catalog_mounted,output [215:0] catalog_label,output [4:0] catalog_label_length,output catalog_boot,
 output core_menu,output pixelOut,hsync,vsync, output _hblank,_vblank,
 output [23:0] cpuAddr, output [15:0] cpuDataOut,
 output [7:0] storage_status, output cache_ready, output [6:0] cache_track,
 output [31:0] cache_fills, output [1:0] diskMotor,
 output [10:0] audio, output cpu_halted, output debug_as,debug_lds,debug_rw,output [15:0] debug_din, output screen_wide);
 assign debug_as=_cpuAS; assign debug_lds=_cpuLDS; assign debug_rw=_cpuRW; assign debug_din=dataControllerDataOut;
 localparam SCSI_DEVS=2, SCSI_CD_DEV=2;
 wire status_turbo=0, machineType=0, scsiPresent=0;
 wire [1:0] configROMSize=0;
 // 0 is the 128K machine. 1 is the separate 512K build; the address decoder already treats that as 512K.
 wire [1:0] configRAMSize=RAM512 ? 2'b01 : 2'b00;
 // boot_hold restarts the guest onto a chosen disk without resetting the SD card.
 reg boot_hold;
 assign core_menu=FPGA_MENU;
 wire guest_pixel;
 wire [24:0] guest_mouse;
 reg [15:0] cursor_x,cursor_y;
 wire [1:0] menu_command;
 wire menu_drive,menu_boot,menu_pair_boot;
 wire [5:0] menu_index,menu_catalog_index;
 // BOOT.DSK's catalog index, from the card reader to Disks > Restart with Write & Paint.
 wire [5:0] startup_index;
 wire [1:0] selected_command=media_cmd!=0 ? media_cmd : menu_command;
 wire selected_media_drive=media_cmd!=0 ? media_drive : menu_drive;
 wire [5:0] selected_media_index=media_cmd!=0 ? media_index : menu_index;
 generate if(FPGA_MENU) begin : native_menu
  mac_disk_menu #(.RAM512(RAM512)) menu(.clk(clk_sys),.reset(reset),.raw_pixel(guest_pixel),.hactive(_hblank),.vactive(_vblank),
   .mouse_in(ps2_mouse),.cursor_x(cursor_x),.cursor_y(cursor_y),
   .catalog_count(catalog_count),.catalog_mounted(catalog_mounted),.catalog_label(catalog_label),.catalog_label_length(catalog_label_length),.catalog_boot(catalog_boot),
   .media_ready(media_ready && media_cmd==0),.media_done(media_done),.media_inserted(media_inserted),.storage_error(storage_status[2]),.startup_index(startup_index),
   .pixel(pixelOut),.filtered_mouse(guest_mouse),.catalog_index(menu_catalog_index),
   .media_cmd(menu_command),.media_drive(menu_drive),.media_index(menu_index),.media_boot(menu_boot),.media_pair_boot(menu_pair_boot),.menu_present(),.menu_open(),.screen_open(),.screen_wide(screen_wide));
 end else begin : host_menu
  assign pixelOut=guest_pixel;assign guest_mouse=ps2_mouse;assign screen_wide=0;
  assign menu_command=0;assign menu_drive=0;assign menu_index=0;assign menu_boot=0;assign menu_pair_boot=0;assign menu_catalog_index=0;
 end endgenerate
 wire _cpuReset,_cpuReset_o,_cpuRW,_cpuAS,_cpuUDS,_cpuLDS,_cpuVMA;
 // The bomb dialog's Restart button is the 68000 RESET instruction. That
 // instruction asserts oRESETn and is not followed by more code, so the CPU
 // must be reset here or execution falls into the next bytes and the dialog
 // is drawn again. Mounted disks and the SD card are left alone.
 wire n_reset = !(reset || boot_hold || !_cpuReset_o);
 wire E_falling,E_rising; wire [2:0] cpuFC,_cpuIPL;
 assign cpuAddr[0]=0;
 wire _cpuVPA = cpuFC==7 ? 1'b0 : ~(!_cpuAS && cpuAddr[23:21]==7);
 wire scsi_bus_hold;
 wire _cpuDTACK = ~(!_cpuAS && cpuAddr[23:21]!=7) | scsi_bus_hold;
 wire clk8,clk8_en_p,clk8_en_n,clk16_en_p,clk16_en_n;
 wire [21:0] memoryAddr;
 wire memoryLatch,_memoryUDS,_memoryLDS,_romOE,_ramOE,_ramWE;
 wire videoBusControl,dioBusControl,cpuBusControl;
 wire selectSCSI,selectSCC,selectIWM,selectVIA,selectRAM,selectROM,selectSEOverlay;
 wire loadPixels,vid_alt,memoryOverlayOn,snd_alt,loadSound,snd_advance;
 wire [21:0] dskReadAddrInt,dskReadAddrExt;
 wire dskReadAckInt,dskReadAckExt;
 wire [15:0] dataControllerDataOut,memoryDataOut;
 wire [1:0] diskEject,diskAct,disk_commit_busy;
 reg [1:0] disk_inserted;
 reg boot_inserted_once,requested_drive;
 reg [1:0] unmap_pending;
 wire unmap_drive=!unmap_pending[0];
 // Keep the old mapping until every accepted sector has drained.
 wire unmap_request=(|unmap_pending) && !(|disk_commit_busy);
 reg [1:0] requested_command;
 reg boot_arm;
 reg [15:0] boot_wait;
 wire cache_media_ready,cache_media_done;
 wire [1:0] image_readonly;
 wire media_allowed;
 // Only a completed two-disk menu boot owns an automatic return. Eject and
 // unmap still finish normally so the guest sees the media change and every
 // accepted sector reaches the card before its mapping can be replaced.
 reg pair_active,requested_pair_boot,requested_return,requested_boot;
 wire boot_pick=FPGA_MENU && media_cmd==0 && menu_command==2 && menu_boot;
 reg [5:0] pair_start;
 wire [1:0] absent_drives=~(disk_inserted | diskEject | diskMotor);
 wire return_drive=!absent_drives[0];
 wire return_disk=RAM512 && pair_active && (|absent_drives) &&
                  selected_command==0 && !boot_hold && !cache_media_done &&
                  !(|unmap_pending) && !(|disk_commit_busy) && cache_media_ready;
 wire [5:0] return_index=pair_start+{5'b0,return_drive};
 always @(posedge clk_sys) begin
  if(reset) begin
   pair_active<=0;requested_pair_boot<=0;requested_return<=0;requested_boot<=0;pair_start<=0;
  end else begin
   if(cache_media_done) begin
    if(requested_pair_boot) pair_active<=!storage_status[2] && disk_inserted[1];
    if(requested_return && storage_status[2]) pair_active<=0;
    requested_pair_boot<=0;requested_return<=0;requested_boot<=0;
   end
   if(return_disk) begin
    requested_return<=1;requested_pair_boot<=0;
   end
   if(media_ready && selected_command!=0) begin
    pair_active<=0;requested_return<=0;
    requested_boot<=boot_pick;
    requested_pair_boot<=boot_pick && menu_pair_boot;
    if(media_cmd==0 && menu_pair_boot) pair_start<=menu_index;
   end
  end
 end
 mac_media_guard media_guard(.enabled(FAT32_CARD),.command(selected_command),
  .target_drive(selected_media_drive),.motor(diskMotor),.inserted(disk_inserted),
  .ejecting(diskEject),.allowed(media_allowed));
 assign media_ready=cache_media_ready && !requested_return && media_allowed && !(|unmap_pending) && !(|disk_commit_busy);
 assign media_done=cache_media_done && !requested_return;
 assign media_inserted=disk_inserted;
 always @(posedge clk_sys) begin
  if(reset) begin disk_inserted<=0;unmap_pending<=0;boot_inserted_once<=0;requested_drive<=0;requested_command<=0;boot_hold<=0;boot_arm<=0;boot_wait<=0;end
  else begin
   if(cache_ready && !boot_inserted_once && !cache_drive) begin disk_inserted[0]<=1;boot_inserted_once<=1;end
   if(unmap_request && cache_media_ready) begin
    unmap_pending[unmap_drive]<=0;requested_drive<=unmap_drive;requested_command<=3;
   end
   if(return_disk) begin requested_drive<=return_drive;requested_command<=2;end
   if(media_ready && selected_command!=0) begin requested_drive<=selected_media_drive;requested_command<=selected_command;end
   if(cache_media_done && !storage_status[2]) begin
    if(requested_command==2) disk_inserted[requested_drive]<=1;
    else if(requested_command==1) boot_inserted_once<=0;
   end
   // An ejected drive stays empty until its next successful mount.
   if(!(FPGA_MENU && menu_command==2 && menu_boot)) begin
    if(diskEject[0] && disk_inserted[0]) begin disk_inserted[0]<=0;unmap_pending[0]<=1;end
    if(diskEject[1] && disk_inserted[1]) begin disk_inserted[1]<=0;unmap_pending[1]<=1;end
   end
   // Choosing a - Boot disk mounts it on drive 0 and restarts the Mac.
   // BOOT.DSK on the card is unchanged, so the next power-on is Write & Paint.
   // Save-disk support: only drive 0 is replaced. Drive 1 keeps its inserted
   // flag and cached mapping, so a data disk mounted before the boot pick is
   // still present for games that save to a second disk. The menu mounts the
   // paired "Name 2" volume on drive 1 before this boot command. The boot
   // pick itself is always a Z-named disk, which the menu never mounts on
   // drive 1, so the two drives can never hold the same image.
   // A two-disk boot clears drive 1 here, then drive 0 below, so both drives
   // are free for the pair even when something was already inserted.
   if(FPGA_MENU && menu_command==2 && !menu_boot && menu_drive) disk_inserted[1]<=0;
   if(boot_pick && !boot_arm && !requested_return) begin
    boot_arm<=1;boot_hold<=1;boot_wait<=0;disk_inserted[0]<=0;
   end
   if(!(FPGA_MENU && menu_command==2 && menu_boot)) boot_arm<=0;
   if(boot_hold && requested_boot && cache_media_done && storage_status[2]) begin boot_hold<=0;boot_wait<=0;end
   else if(boot_hold && requested_boot && cache_media_done && !storage_status[2]) boot_wait<=16'd4000;
   if(boot_wait!=0) begin boot_wait<=boot_wait-1;if(boot_wait==1) boot_hold<=0;end
  end
 end
 // Separate registered memory ports preserve the previous one-clock read
 // latency while allowing both memories to infer Xilinx block RAM.
 reg [15:0] rom_q,ram_q;reg select_rom_q;
 wire [15:0] mem_q=select_rom_q ? rom_q : ram_q;
 // Cursor lives in low memory. Compare those bits on both machine sizes.
 wire cursor_word=memoryAddr[18:17]==2'b00;
 // The two sizes are separate so the 128K memories and attributes stay as they are.
 // cascade_height=1 keeps each 512K tile independent; a cascaded pair fails ADDR15.
 generate
  if(!RAM512) begin : ram128
   (* ram_style="block" *) reg [15:0] ram[0:65535];
   (* rom_style="block" *) reg [15:0] rom[0:32767];
   initial $readmemh("mac-rom.hex",rom);
   always @(posedge clk_sys) begin
    rom_q<=rom[memoryAddr[15:1]];
    ram_q<=ram[memoryAddr[16:1]];
    select_rom_q<=!_romOE;
    if(reset) begin cursor_x<=0;cursor_y<=0;end
    else if(!_ramWE) begin
     if(memoryAddr[16:1]==16'h0418) begin
      if(!_memoryUDS)cursor_y[15:8]<=memoryDataOut[15:8];
      if(!_memoryLDS)cursor_y[7:0]<=memoryDataOut[7:0];
     end
     if(memoryAddr[16:1]==16'h0419) begin
      if(!_memoryUDS)cursor_x[15:8]<=memoryDataOut[15:8];
      if(!_memoryLDS)cursor_x[7:0]<=memoryDataOut[7:0];
     end
    end
    if(!_ramWE) begin
     if(!_memoryUDS) ram[memoryAddr[16:1]][15:8]<=memoryDataOut[15:8];
     if(!_memoryLDS) ram[memoryAddr[16:1]][7:0]<=memoryDataOut[7:0];
    end
   end
  end else begin : ram512
   (* ram_style="block", cascade_height=1 *) reg [15:0] ram[0:262143];
   (* rom_style="distributed" *) reg [15:0] rom[0:32767];
   initial $readmemh("mac-rom.hex",rom);
   always @(posedge clk_sys) begin
    rom_q<=rom[memoryAddr[15:1]];
    ram_q<=ram[memoryAddr[18:1]];
    select_rom_q<=!_romOE;
    if(reset) begin cursor_x<=0;cursor_y<=0;end
    else if(!_ramWE && cursor_word) begin
     if(memoryAddr[16:1]==16'h0418) begin
      if(!_memoryUDS)cursor_y[15:8]<=memoryDataOut[15:8];
      if(!_memoryLDS)cursor_y[7:0]<=memoryDataOut[7:0];
     end
     if(memoryAddr[16:1]==16'h0419) begin
      if(!_memoryUDS)cursor_x[15:8]<=memoryDataOut[15:8];
      if(!_memoryLDS)cursor_x[7:0]<=memoryDataOut[7:0];
     end
    end
    if(!_ramWE) begin
     if(!_memoryUDS) ram[memoryAddr[18:1]][15:8]<=memoryDataOut[15:8];
     if(!_memoryLDS) ram[memoryAddr[18:1]][7:0]<=memoryDataOut[7:0];
    end
   end
  end
 endgenerate
 wire [7:0] disk_byte;
 wire [21:0] disk_wr_addr,disk_wr_addr_ext;wire [15:0] disk_wr_data,disk_wr_data_ext;
 wire disk_wr_req,disk_wr_req_ext,disk_wr_ack;
 wire disk_wr_ack_int,disk_wr_ack_ext,cache_wr_req,cache_wr_drive;
 wire [21:0] cache_wr_addr;wire [15:0] cache_wr_data;
 wire [31:0] disk_writes;wire disk_write_error;
 wire cache_drive;
 // Register the IWM drive selection synchronously before the BRAM address
 // mux; an asynchronous IWM reset must not reach the RAM address pins.
 reg selected_drive;
 always @(posedge clk_sys) if(reset) selected_drive<=0;else selected_drive<=cache_drive;
 wire active_drive=FAT32_CARD && selected_drive;
 wire [6:0] cache_track_int,cache_track_ext;
 assign cache_track=active_drive ? cache_track_ext : cache_track_int;
 wire [15:0] sdram_do = dskReadAckInt ? (active_drive ? 16'hffff : {disk_byte,disk_byte}) :
    dskReadAckExt ? (active_drive ? {disk_byte,disk_byte} : 16'hffff) : mem_q;
 // The GCR committers can outlive the CPU's current IWM selection.
 // Retain a sector's owner through its final durable SD acknowledgement.
 mac_disk_write_mux write_mux(.clk(clk_sys),.reset(reset),.read_drive(active_drive),
 .req0(disk_wr_req),.addr0(disk_wr_addr),.data0(disk_wr_data),.ack0(disk_wr_ack_int),
 .req1(FAT32_CARD && disk_wr_req_ext),.addr1(disk_wr_addr_ext),.data1(disk_wr_data_ext),.ack1(disk_wr_ack_ext),
 .cache_req(cache_wr_req),.cache_addr(cache_wr_addr),.cache_data(cache_wr_data),
 .cache_drive(cache_wr_drive),.cache_ack(disk_wr_ack));
 track_cache #(.FAT32_CARD(FAT32_CARD),.MULTIDISK(FAT32_CARD),.RAM512(RAM512)) cache(
 .clk(clk_sys),.reset(reset),.track(cache_track),.drive(active_drive),
 .addr(active_drive ? dskReadAddrExt : dskReadAddrInt),
 .wr_drive(cache_wr_drive),.wr_addr(cache_wr_addr),
 .wr_data(cache_wr_data),
 .wr_req(cache_wr_req),.wr_ack(disk_wr_ack),.writes(disk_writes),.write_error(disk_write_error),
 .media_cmd(unmap_request ? 2'd3 : return_disk ? 2'd2 : media_ready ? selected_command : 2'd0),
 .media_drive(unmap_request ? unmap_drive : return_disk ? return_drive : selected_media_drive),
 .media_index(return_disk ? return_index : selected_media_index),
 .media_ready(cache_media_ready),.media_done(cache_media_done),.image_readonly(image_readonly),
 .catalog_mounted(catalog_mounted),.catalog_label(catalog_label),.catalog_label_length(catalog_label_length),.catalog_boot(catalog_boot),.catalog_index(catalog_index),.catalog_label_index(FPGA_MENU ? menu_catalog_index : catalog_index),.catalog_name(catalog_name),.catalog_count(catalog_count),.catalog_overflow(catalog_overflow),.startup_index(startup_index),
 .data(disk_byte),.ready(cache_ready),.status(storage_status),.fills(cache_fills),
 .sd_sck(sd_sck),.sd_mosi(sd_mosi),.sd_miso(sd_miso),.sd_cs_n(sd_cs_n));
fx68k fx68k (
	.clk        ( clk_sys ),
	.extReset   ( !_cpuReset ),
	.pwrUp      ( !_cpuReset ),
	.enPhi1     ( clk8_en_p   ),
	.enPhi2     ( clk8_en_n   ),

	.eRWn       ( _cpuRW ),
	.ASn        ( _cpuAS ),
	.LDSn       ( _cpuLDS ),
	.UDSn       ( _cpuUDS ),
	.E          ( ),
	.E_div      ( status_turbo ),
	.E_PosClkEn ( E_falling ),
	.E_NegClkEn ( E_rising ),
	.VMAn       ( _cpuVMA ),
	.FC0        ( cpuFC[0] ),
	.FC1        ( cpuFC[1] ),
	.FC2        ( cpuFC[2] ),
	.BGn        ( ),
	.oRESETn    ( _cpuReset_o ),
	.oHALTEDn   ( cpu_halted ),
	.DTACKn     ( _cpuDTACK ),
	.VPAn       ( _cpuVPA ),
	.HALTn      ( 1'b1 ),
	.BERRn      ( 1'b1 ),
	.BRn        ( 1'b1 ),
	.BGACKn     ( 1'b1 ),
	.IPL0n      ( _cpuIPL[0] ),
	.IPL1n      ( _cpuIPL[1] ),
	.IPL2n      ( _cpuIPL[2] ),
	.iEdb       ( dataControllerDataOut ),
	.oEdb       ( cpuDataOut ),
	.eab        ( cpuAddr[23:1] )
);

addrController_top ac0
(
	.clk(clk_sys),
	.clk8(clk8),
	.clk8_en_p(clk8_en_p),
	.clk8_en_n(clk8_en_n),
	.clk16_en_p(clk16_en_p),
	.clk16_en_n(clk16_en_n),
	.cpuAddr(cpuAddr),
	._cpuUDS(_cpuUDS),
	._cpuLDS(_cpuLDS),
	._cpuRW(_cpuRW),
	._cpuAS(_cpuAS),
	.turbo(status_turbo),
	.configROMSize(configROMSize),
	.scsiPresent(scsiPresent),
	.configRAMSize(configRAMSize),
	.memoryAddr(memoryAddr),
	.memoryLatch(memoryLatch),
	._memoryUDS(_memoryUDS),
	._memoryLDS(_memoryLDS),
	._romOE(_romOE),
	._ramOE(_ramOE),
	._ramWE(_ramWE),
	.videoBusControl(videoBusControl),
	.dioBusControl(dioBusControl),
	.cpuBusControl(cpuBusControl),
	.selectSCSI(selectSCSI),
	.selectSCC(selectSCC),
	.selectIWM(selectIWM),
	.selectVIA(selectVIA),
	.selectRAM(selectRAM),
	.selectROM(selectROM),
	.selectSEOverlay(selectSEOverlay),
	.hsync(hsync),
	.vsync(vsync),
	._hblank(_hblank),
	._vblank(_vblank),
	.loadPixels(loadPixels),
	.vid_alt(vid_alt),
	.memoryOverlayOn(memoryOverlayOn),

	.snd_alt(snd_alt),
	.loadSound(loadSound),
	.snd_advance(snd_advance),

	.dskReadAddrInt(dskReadAddrInt),
	.dskReadAckInt(dskReadAckInt),
	.dskReadAddrExt(dskReadAddrExt),
	.dskReadAckExt(dskReadAckExt),

	.dskLoadAddrInt(22'd0),
	.dskLoadReqInt(1'b0),
	.dskLoadAckInt(),
	.dskLoadAddrExt(22'd0),
	.dskLoadReqExt(1'b0),
	.dskLoadAckExt(),
	.dskLoadWrEn(),
	.dskLoadSelExt(),

	.dskFetchAddrInt(22'd0),
	.dskFetchReqInt(1'b0),
	.dskFetchAckInt(),
	.dskFetchAddrExt(22'd0),
	.dskFetchReqExt(1'b0),
	.dskFetchAckExt(),
	.dskLoadRdEn()
);

dataController_top #(.SCSI_DEVS(SCSI_DEVS), .SCSI_CD_DEV(SCSI_CD_DEV), .KEY_STREAM(KEY_STREAM)) dc0
(
 .cache_ready(cache_ready && !active_drive), .cache_track(cache_track_int),
 .cache_ready_ext(cache_ready && active_drive),.cache_track_ext(cache_track_ext),.cache_drive(cache_drive),
	.clk32(clk_sys),
	.clk8_en_p(clk8_en_p),
	.clk8_en_n(clk8_en_n),
	.clk16_en_n(clk16_en_n),
	.E_rising(E_rising),
	.E_falling(E_falling),
	.machineType(machineType),
	.turbo(status_turbo),
	._systemReset(n_reset),
	._cpuReset(_cpuReset),
	._cpuIPL(_cpuIPL),
	._cpuUDS(_cpuUDS),
	._cpuLDS(_cpuLDS),
	._cpuRW(_cpuRW),
	._cpuVMA(_cpuVMA),
	.cpuDataIn(cpuDataOut),
	.cpuDataOut(dataControllerDataOut),
	.scsi_bus_hold(scsi_bus_hold),
	.cpuAddrRegHi(cpuAddr[12:9]),
	.cpuAddrRegMid(cpuAddr[6:4]),  // for SCSI
	.cpuAddrRegLo(cpuAddr[2:1]),
	.selectSCSI(selectSCSI),
	.selectSCC(selectSCC),
	.selectIWM(selectIWM),
	.selectVIA(selectVIA),
	.selectSEOverlay(selectSEOverlay),
	.cpuBusControl(cpuBusControl),
	.videoBusControl(videoBusControl),
	.memoryDataOut(memoryDataOut),
	.memoryDataIn(sdram_do),
	.memoryLatch(memoryLatch),

	// peripherals
	.ps2_key(ps2_key),
 .key_valid(key_valid),.key_ready(key_ready),
	.capslock(),
	.ps2_mouse(guest_mouse),
	// serial uart
	.serialIn(1'b1),
	.serialOut(),
	.serialCTS(1'b0), // Always-ready virtual serial sink (no physical printer).
	.serialRTS(),

	// rtc unix ticks
	.timestamp(33'd0),

	// video
	._hblank(_hblank),
	._vblank(_vblank),
	.pixelOut(guest_pixel),
	.loadPixels(loadPixels),
	.vid_alt(vid_alt),

	.memoryOverlayOn(memoryOverlayOn),

	.audioOut(audio),
	.snd_alt(snd_alt),
	.loadSound(loadSound),
	.snd_advance(snd_advance),

	// floppy disk interface
	.insertDisk(disk_inserted),
	.img800k(2'b0),
	// the drive mechanism, from mac_model
	.drive800k(1'b0),
	// medium sidedness from each floppy_loader
	.mediaSides(2'b0),
	.diskEject(diskEject),.diskCommitBusy(disk_commit_busy),
	.dskReadAddrInt(dskReadAddrInt),
	.dskReadAckInt(dskReadAckInt),
	.dskReadAddrExt(dskReadAddrExt),
	.dskReadAckExt(dskReadAckExt),
	.diskMotor(diskMotor),
	.diskAct(diskAct),

	.writeProtect({write_protect,write_protect} | image_readonly),
	.dskWriteAddrInt(disk_wr_addr),
	.dskWriteDataInt(disk_wr_data),
	.dskWriteReqInt(disk_wr_req),
	.dskWriteAckInt(disk_wr_ack_int),
	.dskWriteAddrExt(disk_wr_addr_ext),
	.dskWriteDataExt(disk_wr_data_ext),
	.dskWriteReqExt(disk_wr_req_ext),
	.dskWriteAckExt(disk_wr_ack_ext),

	.dskCommitDoneInt(),
	.dskCommitAddrInt(),
	.dskCommitDoneExt(),
	.dskCommitAddrExt(),

	// block device interface for scsi disk
	.img_mounted(2'b0),
	.img_size(32'b0),
	.cd_enable(1'b0),
	.io_lba(),
	.io_rd(),
	.io_wr(),
	.io_ack(2'b0),

	.sd_buff_addr(8'b0),
	.sd_buff_addr_hi(5'b0),   // CD whole-frame bursts
	.sd_buff_dout(16'b0),
	.sd_buff_din(),
	.sd_buff_wr(1'b0),

	// CD-DA pair, summed into the Mac's audio by cd_mix above (DC-blocked first)
	.cd_snd_l(),
	.cd_snd_r(),

	// block device interface for the HD20 (slot 5)
	.dcd_sd_lba(),
	.dcd_sd_rd(),
	.dcd_sd_wr(),
	.dcd_sd_ack(1'b0),
	.dcd_sd_buff_addr(8'b0),
	.dcd_sd_buff_dout(16'b0),
	.dcd_sd_buff_din(),
	.dcd_sd_buff_wr(1'b0),
	.dcd_img_mounted(1'b0),
	.dcd_img_size(64'b0),
	.dcd_img_readonly(1'b1)
);


endmodule
