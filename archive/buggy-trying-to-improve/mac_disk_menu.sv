// Native monochrome Disks overlay. Observes real guest pixels and CPU cursor;
// never modifies guest RAM or draws a replacement desktop/startup screen.
module mac_disk_menu #(parameter bit RAM512=0)(
 input wire clk,reset,raw_pixel,hactive,vactive,
 input wire [24:0] mouse_in,
 input wire [15:0] cursor_x,cursor_y,
 input wire [6:0] catalog_count,input wire [1:0] catalog_mounted,
 input wire [215:0] catalog_label,input wire [4:0] catalog_label_length,input wire catalog_boot,
 input wire media_ready,media_done,input wire [1:0] media_inserted,input wire storage_error,
 // menu_key is one clock per Esc press. It opens Disks with or without a menu bar.
 input wire menu_key,
 // restart stays high until mac128_top resets the whole Mac side.
 output reg restart,
 output reg pixel,output reg [24:0] filtered_mouse,
 output wire [5:0] catalog_index,
 output reg [1:0] media_cmd,output reg media_drive,output reg [5:0] media_index,output reg media_boot,
 output reg menu_present,output reg menu_open,output reg screen_open,output reg screen_wide
);
 `include "mac_menu_font.vh"
 `include "mac_about_logo.vh"
 reg [10:0] capture_x,capture_y;
 reg previous_h,previous_v;
 wire sample=previous_h && hactive && vactive && capture_x>=4 && capture_x<516 && capture_y<684;
 wire [9:0] px=10'(capture_x-4);
 wire [8:0] py=capture_y[9:1];
 reg [9:0] top_white,bottom_white,rule_black,ink;
 reg [1:0] seen_frames,absent_frames,finder_seen,finder_absent;
 reg finder_menus;
 wire valid_bar=top_white>340 && bottom_white>340 && rule_black>475 && ink>5 && ink<170;
 // Finder's menu bar ends at Special (x=162..205). Screen is drawn on that
 // blank right side. Disks stays in the last position of any menu bar, so a
 // game can change disks. Two titles there covered a game's last menu.
 reg [8:0] finder_bad; reg [7:0] right_ink;
 wire special_hit=px>=162 && px<206 && py>=5 && py<=13;
 wire [5:0] special_col=special_hit ? 6'(px-162) : 6'd0;
 wire [43:0] special_bits=finder_special_row(4'(py-5));
 wire right_title=px>=220 && px<506 && py>=5 && py<=14;
 wire finder_bar=valid_bar && finder_bad<8 && right_ink<6;
 function automatic [43:0] finder_special_row(input [3:0] row);
  case(row)
   4'd0:finder_special_row=44'h70000003003;
   4'd1:finder_special_row=44'hc8000000003;
   4'd2:finder_special_row=44'hc1f0f0e31e3;
   4'd3:finder_special_row=44'he1999993233;
   4'd4:finder_special_row=44'h719999831f3;
   4'd5:finder_special_row=44'h3999f983333;
   4'd6:finder_special_row=44'h19998183333;
   4'd7:finder_special_row=44'h99998993333;
   4'd8:finder_special_row=44'h71f0f0e31f3;
   default:finder_special_row=0;
  endcase
 endfunction
 // Recognize only the real patched Finder About text, excluding its cursor.
 // One row ROM is reused as the raster scans; no guest-memory modification.
 reg [5:0] about_bad0,about_bad1;
 reg about_visible;
 wire sig0=px>=171 && px<351 && py>=70 && py<82;
 wire sig1=px>=166 && px<346 && py>=196 && py<208;
 wire [6:0] sig_row=sig0 ? 7'(py-70) : 7'(32'(py)-184);
 wire [8:0] sig_x=sig0 ? 9'(px-171) : 9'(px-166);
 wire [179:0] sig_bits=about_signature_row(sig_row);
 wire over_cursor=(16'(px)+1>=cursor_x && 16'(px)<cursor_x+15 &&
                   {7'b0,py}+1>=cursor_y && {7'b0,py}<cursor_y+15);
 wire [189:0] logo_bits=about_logo_row(7'(py-91));
 always @(posedge clk)begin
  if(reset)begin about_bad0<=0;about_bad1<=0;about_visible<=0;end
  else begin
   if(vactive && !previous_v)begin about_bad0<=0;about_bad1<=0;end
   if(sample && !capture_y[0] && !over_cursor && (sig0 || sig1) &&
      raw_pixel==sig_bits[179-sig_x])begin
    if(sig0 && about_bad0<63)about_bad0<=about_bad0+1'b1;
    if(sig1 && about_bad1<63)about_bad1<=about_bad1+1'b1;
   end
   if(!vactive && previous_v)about_visible<=about_bad0<6 && about_bad1<6;
  end
 end
 reg [2:0] page;
 reg [2:0] help_page;
 reg [3:0] load_row;
 reg [215:0] labels[0:11];reg [4:0] lengths[0:11];reg [1:0] mounted[0:11];reg boot_row[0:11];
 wire [6:0] scan_index=7'(page)*12+{3'b0,load_row};
 // A boot click looks at the next card file. copy_disks.py writes that file
 // immediately after the Z disk, with a Y and the same seven letters.
 reg pair_check,pending_boot;
 reg [7:0] pair_index;
 reg [5:0] boot_index;
 // Before a boot, one pass over the card finds the volume named Save Games.
 reg searching,save_found;
 reg [5:0] search_index,save_index;
 // Two-disk game: a guest eject of drive 2 swaps disk 2 and Save Games.
 // drive0_index/drive1_index are the last files this menu put in each drive.
 reg swap_armed,swap_pending,last_inserted1;
 reg [5:0] pair_disk,drive0_index,drive1_index;
 reg [24:0] swap_wait;
 // forced keeps Disks drawn after Esc, when the screen has no menu bar.
 reg forced;
 assign catalog_index=pair_check ? pair_index[5:0] : searching ? search_index : scan_index[5:0];
 reg mouse_toggle,last_button,owned,help_open,waiting_ack;
 reg [2:0] message;
 wire title_hit=cursor_x>=448 && cursor_x<506 && cursor_y<19;
 // Screen sits beside Disks. The disk list already ends at the bottom of the 342-line picture.
 wire screen_title_hit=cursor_x>=388 && cursor_x<448 && cursor_y<19;
 wire screen_panel_hit=cursor_x>=324 && cursor_x<448 && cursor_y>=20 && cursor_y<64;
 wire panel_hit=cursor_x>=268 && cursor_x<508 && cursor_y>=20 && cursor_y<324;
 wire [15:0] selected_row=(cursor_y-22)/20;
 wire event_now=mouse_in[24]!=mouse_toggle;
 wire press=event_now && mouse_in[0] && !last_button;
 wire release_button=event_now && !mouse_in[0] && last_button;
 // Screen clicks belong to Finder. A game keeps that click for its own menu.
 wire capture_press=(menu_present || forced) && (menu_open || help_open || title_hit || (finder_menus && (screen_open || screen_title_hit)));
 wire [6:0] selected_index=7'(page)*12+7'(selected_row);
 integer n;
 always @(posedge clk)begin
  if(reset)begin
   capture_x<=0;capture_y<=0;previous_h<=0;previous_v<=0;
   top_white<=0;bottom_white<=0;rule_black<=0;ink<=0;finder_bad<=0;right_ink<=0;seen_frames<=0;absent_frames<=0;finder_seen<=0;finder_absent<=0;menu_present<=0;finder_menus<=0;
   page<=0;help_page<=0;load_row<=0;mouse_toggle<=0;last_button<=0;owned<=0;help_open<=0;menu_open<=0;screen_open<=0;screen_wide<=0;
   filtered_mouse<=0;media_cmd<=0;media_drive<=0;media_index<=0;media_boot<=0;waiting_ack<=0;message<=0;
   pair_check<=0;pending_boot<=0;pair_index<=0;boot_index<=0;
   searching<=0;save_found<=0;search_index<=0;save_index<=0;
   swap_armed<=0;swap_pending<=0;last_inserted1<=0;pair_disk<=0;drive0_index<=0;drive1_index<=0;swap_wait<=0;
   forced<=0;restart<=0;
   for(n=0;n<12;n=n+1)begin labels[n]<=0;lengths[n]<=0;mounted[n]<=0;boot_row[n]<=0;end
  end else begin
   previous_h<=hactive;previous_v<=vactive;
   if(vactive && !previous_v)begin capture_y<=0;top_white<=0;bottom_white<=0;rule_black<=0;ink<=0;finder_bad<=0;right_ink<=0;end
   else if(!hactive && previous_h && vactive)capture_y<=capture_y+1'b1;
   if(hactive && !previous_h)capture_x<=1;
   else if(hactive && vactive)capture_x<=capture_x+1'b1;
   if(sample && !capture_y[0])begin
    if(px>=10 && px<502)begin
     if(py==1 && raw_pixel)top_white<=top_white+1'b1;
     if(py==17 && raw_pixel)bottom_white<=bottom_white+1'b1;
     if(py==19 && !raw_pixel)rule_black<=rule_black+1'b1;
    end
    if(py==9 && px>=16 && px<220 && !raw_pixel)ink<=ink+1'b1;
    // Bit 1 is black. raw_pixel 1 is white, so equality is a mismatch.
    if(special_hit && !over_cursor && raw_pixel==special_bits[6'd43-special_col] && finder_bad<400)finder_bad<=finder_bad+1'b1;
    if(right_title && !over_cursor && !raw_pixel && right_ink<255)right_ink<=right_ink+1'b1;
   end
   if(!vactive && previous_v)begin
    // Any Macintosh menu bar gets Disks in the last position.
    if(valid_bar)begin absent_frames<=0;if(seen_frames<2)seen_frames<=seen_frames+1'b1;if(seen_frames>=1)menu_present<=1;end
    else begin seen_frames<=0;if(absent_frames<3)absent_frames<=absent_frames+1'b1;if(absent_frames>=2)menu_present<=0;end
    // Screen is the second title, and only Finder has room for it.
    if(finder_bar)begin finder_absent<=0;if(finder_seen<2)finder_seen<=finder_seen+1'b1;if(finder_seen>=1)finder_menus<=1;end
    else begin finder_seen<=0;if(finder_absent<3)finder_absent<=finder_absent+1'b1;if(finder_absent>=2)finder_menus<=0;end
   end
   // Hold the visible page while catalog_index reads the next file or searches.
   if(!pair_check && !searching)begin
    mounted[load_row]<=scan_index<catalog_count ? catalog_mounted : 2'b0;
    labels[load_row]<=scan_index<catalog_count ? catalog_label : 216'd0;
    lengths[load_row]<=scan_index<catalog_count ? catalog_label_length : 5'd0;
    boot_row[load_row]<=scan_index<catalog_count && catalog_boot;
    load_row<=load_row==11 ? 0 : load_row+1'b1;
   end
   if(!menu_present && !forced)begin menu_open<=0;help_open<=0;screen_open<=0;end
   if(!finder_menus)screen_open<=0;
   if(forced && !menu_open && !help_open)forced<=0;
   if(media_cmd!=0 && media_ready)begin
    media_cmd<=0;media_boot<=0;waiting_ack<=1;
    if(media_cmd==2 && media_drive)drive1_index<=media_index;
    if(media_cmd==2 && !media_drive)drive0_index<=media_index;
   end
   if(media_done && waiting_ack)begin
    waiting_ack<=0;
    // Disk 2 is in. Now mount the startup disk and restart. A failed disk 2
    // mount stays on the error line and does not boot without it.
    if(pending_boot && !storage_error)begin
     pending_boot<=0;media_index<=boot_index;media_drive<=0;media_cmd<=2;media_boot<=1;message<=2;
    end else begin pending_boot<=0;message<=storage_error ? 3 : 0;if(!storage_error)menu_open<=0;end
   end
   if(event_now)begin
    mouse_toggle<=mouse_in[24];last_button<=mouse_in[0];
    // Relative motion stays unmodified, preserving actual ROM cursor tracking.
    filtered_mouse<={~filtered_mouse[24],mouse_in[23:1],(owned || (press && capture_press)) ? 1'b0 : mouse_in[0]};
   end
   if(press && capture_press)begin
    owned<=1;
    if(help_open)begin
     if(cursor_x>=40 && cursor_x<53 && cursor_y>=49 && cursor_y<62)help_open<=0;
     else if(cursor_y>=280 && cursor_y<302)begin
      if(cursor_x>=48 && cursor_x<129 && help_page!=0)help_page<=help_page-1'b1;
      else if(cursor_x>=408 && cursor_x<465 && help_page<4)help_page<=help_page+1'b1;
     end
    end
    else if(finder_menus && screen_title_hit)begin screen_open<=!screen_open;menu_open<=0;end
    else if(title_hit)begin menu_open<=!menu_open;screen_open<=0;message<=0;end
    else if(screen_open)begin if(!screen_panel_hit)screen_open<=0;end
    else if(!panel_hit)menu_open<=0;
   end
   if(release_button && owned)begin
    owned<=0;
    if(screen_open && screen_panel_hit)begin
     // 512 x 342 keeps the centered 640x480 picture. 1024 x 600 fills that panel.
     if(cursor_y>=22 && cursor_y<42)screen_wide<=0;
     else if(cursor_y>=42 && cursor_y<62)screen_wide<=1;
     screen_open<=0;
    end else if(menu_open && panel_hit && media_cmd==0 && !waiting_ack && !pair_check && !pending_boot)begin
     if(cursor_y>=22 && cursor_y<262 && selected_index<catalog_count)begin
      // A Z-named disk only runs as the startup disk. Mount it on drive 0 and
      // let mac128_top restart the Mac. Write & Paint stays BOOT.DSK on the card.
      // The next file is disk 2. A following Z file, or the end of the list,
      // means this startup disk has no partner. Fokker is one of those.
      if(boot_row[selected_row[3:0]])begin
       if(mounted[selected_row[3:0]][0])message<=4;
       else begin boot_index<=selected_index[5:0];pair_index<={1'b0,selected_index}+8'd1;searching<=1;search_index<=0;save_found<=0;end
      end
      else if(mounted[selected_row[3:0]]!=0)message<=4;
      else if(media_inserted==3)message<=1;
      else begin media_index<=selected_index[5:0];media_drive<=media_inserted[0];media_cmd<=2;media_boot<=0;message<=2;end
     end else if(cursor_y>=262 && cursor_y<282)begin
      // Zone split 345 matches the drawn text: "Previous" spans ~x278-335 and
      // "Next" ~x350-412. The old 388 split put the visible "Next" word inside
      // the Previous zone, so clicking it on page 0 did nothing.
      if(cursor_x<345 && page!=0)page<=page-1'b1;
      else if(cursor_x>=345 && (7'(page)+1)*12<catalog_count)page<=page+1'b1;
     end else if(cursor_y>=282 && cursor_y<302)begin menu_open<=0;help_open<=1;help_page<=0;end
     // Restart Write & Paint replaces Rescan. A restart also rescans the card.
     else if(cursor_y>=302 && message==0)restart<=1;
    end
   end
   if(searching)begin
    if(catalog_label[215:136]=="Save Games" && catalog_label_length==10 && !catalog_boot)begin save_found<=1;save_index<=search_index;end
    if(7'(search_index)+1>=catalog_count || search_index==63)begin searching<=0;pair_check<=1;end
    else search_index<=search_index+1'b1;
   end
   if(pair_check && media_cmd==0 && !waiting_ack)begin
    pair_check<=0;
    // Next file is present and is not another startup disk: put it in drive 1.
    if(pair_index<catalog_count && !catalog_boot)begin
     media_index<=pair_index[5:0];media_drive<=1;media_cmd<=2;media_boot<=0;message<=2;pending_boot<=1;
     swap_armed<=save_found;pair_disk<=pair_index[5:0];
    end else begin media_index<=boot_index;media_drive<=0;media_cmd<=2;media_boot<=1;message<=2;swap_armed<=0;end
   end
   // The game ejected drive 2. After half a second, put in the other disk of
   // the pair: disk 2 out brings Save Games, Save Games out brings disk 2.
   // Finder ejects stay manual. A disk put in with Esc cancels the swap.
   last_inserted1<=media_inserted[1];
   if(swap_armed && last_inserted1 && !media_inserted[1] && !finder_menus &&
      media_cmd==0 && !waiting_ack && !pair_check && !pending_boot && !searching)begin
    swap_pending<=1;swap_wait<=25'd16250000;
   end
   if(swap_pending && media_inserted[1])swap_pending<=0;
   else if(swap_pending && media_cmd==0 && !waiting_ack && !pair_check && !pending_boot && !searching)begin
    if(swap_wait!=0)swap_wait<=swap_wait-1'b1;
    else begin
     swap_pending<=0;
     if(!(media_inserted[0] && drive0_index==(drive1_index==pair_disk ? save_index : pair_disk)))begin
      media_index<=drive1_index==pair_disk ? save_index : pair_disk;media_drive<=1;media_cmd<=2;media_boot<=0;
     end
    end
   end
   // Esc opens Disks on any screen, and Esc again closes it.
   if(menu_key)begin
    if(menu_open || help_open || screen_open)begin menu_open<=0;help_open<=0;screen_open<=0;forced<=0;end
    else begin menu_open<=1;forced<=1;message<=0;end
   end
  end
 end
 // Build one text bitmap sequentially. One font/advance lookup, not27 parallel
 // glyph ROMs. The synchronous next-pixel read keeps the original raster phase.
 // 512K build keeps block RAM for the Mac memory and the VGA screen, so this plane uses lookup tables.
 (* ram_style=RAM512 ? "distributed" : "block" *) reg text_plane[0:175103];
 reg text_pixel,text_read_valid,text_ready,dirty;
 reg [2:0] render_state;
 reg [17:0] clear_address;
 reg [2:0] last_help_page;
 reg last_open,last_help,last_screen;reg [2:0] last_page;reg [2:0] last_message;
 reg [6:0] last_count;
 reg render_help,render_menu,render_screen;
 reg [4:0] render_line,render_last;reg [5:0] render_char;
 reg [439:0] render_text;
 reg [9:0] render_x,render_start_x;
 reg [8:0] render_y;
 reg [3:0] glyph_row,glyph_column;
 wire [7:0] render_character=render_text[439:432];
 wire [15:0] render_bits=menu_font_row(render_character,glyph_row);
 wire [4:0] render_advance=menu_font_advance(render_character);
 wire [17:0] render_address=18'(render_y+9'(glyph_row))*512+18'(render_x+10'(glyph_column));
 function automatic [439:0] line_text(input [4:0] line_number);
 integer q;
 begin
  case(line_number)
   0:line_text="Disks                                                  ";
   13:begin
    if(catalog_count<=12)line_text="                                                       ";
    else if(page==0)line_text="                  Next                                 ";
    else if((7'(page)+1)*12>=catalog_count)line_text="Previous                                               ";
    else line_text="Previous          Next                                 ";
   end
   14:line_text="Instructions / credits                                 ";
   29:line_text="512 x 342                                              ";
   30:line_text="1024 x 600                                             ";
   31:line_text="Screen                                                 ";
   15:case(message)
    1:line_text="Eject software disk first                              ";
    2:line_text="Opening disk...                                        ";
    3:line_text="Disk operation failed                                  ";
    4:line_text="Already inserted                                       ";
    default:line_text="Restart Write & Paint                                  ";
   endcase
   16:line_text="Instructions / Credits                                 ";
   26:line_text="Previous                                               ";
   27:line_text="Next                                                   ";
   28:case(help_page)
    0:line_text="1 of 5                                                 ";
    1:line_text="2 of 5                                                 ";
    2:line_text="3 of 5                                                 ";
    3:line_text="4 of 5                                                 ";
    4:line_text="5 of 5                                                 ";
    default:line_text="                                                       ";
   endcase
   17,18,19,20,21,22,23,24,25:begin
    line_text="                                                       ";
    case(help_page)
     0:case(line_number)
      17:line_text="Using your Macintosh                                   ";
      18:line_text="                                                       ";
      19:line_text="Double-click a disk, then an application to open it.   ";
      20:line_text="Choose File > Quit to return to Finder.                ";
      21:line_text="Closing a MacPaint document leaves its tools open.     ";
      22:line_text="                                                       ";
      23:line_text="Use the keyboard and trackball to control the Mac.     ";
      24:line_text="Alt is Command. Windows/Meta is Option.                ";
      default:;
     endcase
     1:case(line_number)
      17:line_text="Changing disks                                         ";
      18:line_text="                                                       ";
      19:line_text="Keep Write & Paint, the startup disk, inserted.        ";
      20:line_text="Choose a game from Disks to use the second drive.      ";
      21:line_text="Esc opens Disks anywhere, even inside a game.          ";
      22:line_text="To change games, quit the application first.           ";
      23:line_text="Select its disk in Finder and choose File > Eject.     ";
      24:line_text="A name ending in - Boot restarts the Mac on that disk. ";
      25:line_text="In a game, Eject swaps disk 2 and Save Games.          ";
      default:;
     endcase
     2:case(line_number)
      17:line_text="Saving your work                                       ";
      18:line_text="                                                       ";
      19:line_text="Save documents normally inside the Macintosh.          ";
      20:line_text="Changes go into the disk image on the microSD.         ";
      21:line_text="Wait for saving to finish before powering off.         ";
      22:line_text="                                                       ";
      23:line_text="Power off before removing the physical card.           ";
      24:line_text="Add disk images with scripts/copy_disks.py on a PC.    ";
      25:line_text="Reinsert the card and boot to see the new disks.       ";
      default:;
     endcase
     3:case(line_number)
      17:line_text="JMR's Macintosh on FPGA                                ";
      18:line_text="                                                       ";
      19:line_text="JMR integration: FPGA boards, SD card storage,         ";
      20:line_text="disk selection, trackball input and native menus.      ";
      21:line_text="                                                       ";
      22:line_text="Original ROM, System, Finder, applications and         ";
      23:line_text="Chicago font: Apple and their respective authors.      ";
      24:line_text="                                                       ";
      25:line_text="These added menus are custom FPGA overlays.            ";
      default:;
     endcase
     4:case(line_number)
      17:line_text="Core credits                                           ";
      18:line_text="                                                       ";
      19:line_text="68000 processor: fx68k.                                ";
      20:line_text="Macintosh hardware: MacPlus / MiSTer components.       ";
      21:line_text="Verilator runs the same circuit in simulation.         ";
      22:line_text="                                                       ";
      23:line_text="Source code and full license notices:                  ";
      24:line_text="github.com/jmrothberg/Macintosh                        ";
      25:line_text="See THIRD_PARTY.md and the source licenses.            ";
      default:;
     endcase
     default:;
    endcase
   end
   default:begin
    line_text={labels[line_number-1],{28{8'h20}}};
    for(q=0;q<27;q=q+1)if(q>=lengths[line_number-1])line_text[439-q*8 -: 8]=8'h20;
    // The seven bytes are space, hyphen, space, Boot. The row clips at the panel edge.
    if(line_number>=1 && line_number<=12 && boot_row[line_number-1])begin
     for(q=0;q<7;q=q+1)if(lengths[line_number-1]+q<55)
      line_text[439-(lengths[line_number-1]+q)*8 -: 8]=(56'h202D20426F6F74>>(8*(6-q)));
    end
   end
  endcase
 end endfunction
 // Explicit single write port allows clear/render addresses to share BRAM.
 // Screen title stops before the Disks title. The wide item is 72 pixels.
 wire [9:0] render_width=render_line>=29 ? (render_line==31 ? 10'd50 : 10'd80) : render_help ? (render_line>=26 ? (render_line==26 ? 80 : 50) : 408) : 10'd228;
 wire render_inside=render_x+10'(glyph_column)<render_start_x+render_width && render_x+10'(glyph_column)<506 && render_y+9'(glyph_row)<342;
 wire text_write=!reset && (render_state==1 || (render_state==3 && render_inside));
 wire [17:0] text_write_address=render_state==1 ? clear_address : render_address;
 wire text_write_data=render_state==1 ? 1'b0 : render_bits[15-glyph_column];
 always @(posedge clk)if(text_write)text_plane[text_write_address]<=text_write_data;
 // Fetch next X in advance; validity stays outside the RAM output register.
 wire next_valid=px<511 && py<342;
 wire [17:0] next_address=next_valid ? {py,9'b0}+18'(px+1) : 18'd0;
 always @(posedge clk)begin
  text_pixel<=text_plane[next_address];text_read_valid<=next_valid;
 end
 always @(posedge clk)begin
  if(reset)begin
   render_state<=0;clear_address<=0;text_ready<=0;dirty<=1;
   last_help_page<=0;last_open<=0;last_help<=0;last_screen<=0;last_page<=0;last_message<=0;last_count<=0;
   render_help<=0;render_menu<=0;render_screen<=0;render_line<=0;render_last<=0;render_char<=0;
   render_text<=0;render_x<=0;render_start_x<=0;render_y<=0;glyph_row<=0;glyph_column<=0;
  end else begin
   last_help_page<=help_page;last_open<=menu_open;last_help<=help_open;last_screen<=screen_open;last_page<=page;last_message<=message;last_count<=catalog_count;
   case(render_state)
    0:if(dirty)begin
     dirty<=0;text_ready<=0;clear_address<=0;render_state<=1;
     render_help<=help_open;render_menu<=menu_open;render_screen<=screen_open;render_line<=0;render_last<=31;
    end
    1:begin
     if(clear_address==175103)render_state<=2;else clear_address<=clear_address+1'b1;
    end
    2:begin
     render_text<=line_text(render_line);render_char<=0;glyph_row<=0;glyph_column<=0;
     if(render_line==31)begin render_x<=396;render_start_x<=396;render_y<=1;end
     else if(render_line==30)begin render_x<=344;render_start_x<=344;render_y<=42;end
     else if(render_line==29)begin render_x<=344;render_start_x<=344;render_y<=22;end
     else if(render_line==0)begin render_x<=456;render_start_x<=456;render_y<=1;end
     else if(render_line<16)begin render_x<=278;render_start_x<=278;render_y<=9'(22+(32'(render_line)-1)*20);end
     else if(render_line==28)begin render_x<=237;render_start_x<=237;render_y<=283;end
     else if(render_line==27)begin render_x<=421;render_start_x<=421;render_y<=283;end
     else if(render_line==26)begin render_x<=60;render_start_x<=60;render_y<=283;end
     else if(render_line==16)begin render_x<=184;render_start_x<=184;render_y<=48;end
     else begin render_x<=50;render_start_x<=50;render_y<=9'(80+(32'(render_line)-17)*20);end
     render_state<=3;
    end
    3:begin
     if(glyph_column+1>=render_advance || glyph_column==15)begin
      glyph_column<=0;
      if(glyph_row==14)begin
       glyph_row<=0;render_x<=render_x+10'(render_advance);render_text<={render_text[431:0],8'h20};
       if(render_char==54 || render_x+10'(render_advance)>=render_start_x+render_width || render_x+10'(render_advance)>=506)begin
        // Disks, help, and Screen each skip the lines they do not draw. Line 31 is the Screen title.
        if(render_line==31)begin text_ready<=1;render_state<=0;end
        else begin
         if(render_line==0) render_line<=render_help?16:render_menu?1:render_screen?29:31;
         else if(render_line==15 || render_line==28 || render_line==30) render_line<=31;
         else render_line<=render_line+1'b1;
         render_state<=2;
        end
       end else render_char<=render_char+1'b1;
      end else glyph_row<=glyph_row+1'b1;
     end else glyph_column<=glyph_column+1'b1;
    end
    default:render_state<=0;
   endcase
   if(last_help_page!=help_page || last_open!=menu_open || last_help!=help_open || last_screen!=screen_open || last_page!=page || last_message!=message || last_count!=catalog_count ||
      (scan_index<catalog_count && !pair_check && !searching && (labels[load_row]!=catalog_label || boot_row[load_row]!=catalog_boot)))dirty<=1;
  end
 end
 reg overlay,selected;
 reg [15:0] arrow_data,arrow_mask;
 integer ax,ay,row;
 always @*begin
  pixel=raw_pixel;overlay=0;selected=0;arrow_data=0;arrow_mask=0;ax=0;ay=0;row=0;
  if(sample && (menu_present || forced))begin
   if(finder_menus && about_visible && px>=161 && px<351 && py>=91 && py<186)begin
    overlay=1;pixel=!logo_bits[189-(px-161)];
   end
   if(finder_menus && px>=388 && px<448 && py<19)begin overlay=1;selected=screen_open;pixel=!selected;end
   if(px>=448 && px<506 && py<19)begin overlay=1;selected=menu_open;pixel=!selected;end
   if(finder_menus && screen_open && px>=324 && px<448 && py>=20 && py<64)begin
    overlay=1;pixel=1;
    if(px==324 || px==447 || py==20 || py==63)pixel=0;
    if(py>=22 && py<42)selected=screen_panel_hit && cursor_y>=22 && cursor_y<42;
    else if(py>=42 && py<62)selected=screen_panel_hit && cursor_y>=42 && cursor_y<62;
    if(selected && px>324 && px<447)pixel=0;
    // Mark the size currently sent to the monitor.
    if(px>=332 && px<=334 && ((screen_wide==0 && py>=30 && py<=32) || (screen_wide==1 && py>=50 && py<=52)))
     pixel=selected?1'b1:1'b0;
   end
   if(menu_open && px>=268 && px<508 && py>=20 && py<324)begin
    overlay=1;pixel=1;
    if(px==268 || px==507 || py==20 || py==323)pixel=0;
    if(py>=22 && py<262)begin
     row=(32'(py)-22)/20;
     selected=panel_hit && cursor_y>=22 && cursor_y<262 && 32'(selected_row)==row && (32'(page)*12+row)<32'(catalog_count);
    end
    // Hover feedback for the Previous/Next row, limited to the half whose
    // action is available. Split 345 matches the click zones and drawn text.
    if(py>=262 && py<282)begin
     selected=panel_hit && cursor_y>=262 && cursor_y<282 &&
      ((cursor_x<345 && page!=0 && px<345) ||
       (cursor_x>=345 && (7'(page)+1)*12<catalog_count && px>=345));
    end
    if(selected && px>268 && px<507)pixel=0;
    if(py>=22 && py<262 && mounted[row]!=0 &&
       ((px==271 && (py-22)%20==8) || (px==272 && (py-22)%20==9) ||
        (px==273 && (py-22)%20==10) || (px==274 && (py-22)%20==9) ||
        (px==275 && (py-22)%20==8) || (px==276 && (py-22)%20==7)))pixel=selected;

   end
   if(help_open && px>=32 && px<480 && py>=42 && py<310)begin
    overlay=1;pixel=1;
    if(px==32 || px==479 || py==42 || py==309 || py==67 || py==272)pixel=0;
    // Macintosh document-window title stripes, interrupted by close box/title.
    if(py>=47 && py<=63 && (py-47)%4==0 && px>=36 && px<476 &&
       !(px>=38 && px<=55) && !(px>=176 && px<=335))pixel=0;
    if(px>=40 && px<=52 && py>=49 && py<=61 && (px==40 || px==52 || py==49 || py==61))pixel=0;
    // Rounded one-pixel button outlines, with a white inset at each corner.
    if(py>=280 && py<=301)begin
     if(((px>=51 && px<=125) || (px>=411 && px<=461)) && (py==280 || py==301))pixel=0;
     if((px==48 || px==128 || px==408 || px==464) && py>=282 && py<=299)pixel=0;
     if((px==49 || px==127 || px==409 || px==463) && (py==281 || py==300))pixel=0;
     if((px==50 || px==126 || px==410 || px==462) && (py==280 || py==301))pixel=0;
    end
   end
   if(overlay && text_ready && text_read_valid && text_pixel)begin
    pixel=selected ? 1'b1 : 1'b0;
    if(help_open && py>=283 && py<299 &&
       ((px>=57 && px<125 && help_page==0) || (px>=419 && px<460 && help_page==4)))pixel=px[0]^py[0];
   end
   // Draw the original ROM arrow only where our overlay covered guest pixels.
   ax=32'(px)-32'(cursor_x)+1;ay=32'(py)-32'(cursor_y)+1;
   if(overlay && ax>=0 && ax<16 && ay>=0 && ay<16)begin
    arrow_data=menu_arrow_data(4'(ay));arrow_mask=menu_arrow_mask(4'(ay));
    if(arrow_mask[15-ax])pixel=!arrow_data[15-ax];
   end
  end
 end
endmodule
