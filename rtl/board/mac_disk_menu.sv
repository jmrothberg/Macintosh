// Native monochrome Disks overlay. Observes real guest pixels and CPU cursor;
// never modifies guest RAM or draws a replacement desktop/startup screen.
module mac_disk_menu(
 input wire clk,reset,raw_pixel,hactive,vactive,
 input wire [24:0] mouse_in,
 input wire [15:0] cursor_x,cursor_y,
 input wire [6:0] catalog_count,input wire [1:0] catalog_mounted,
 input wire [215:0] catalog_label,input wire [4:0] catalog_label_length,
 input wire media_ready,media_done,input wire [1:0] media_inserted,input wire storage_error,
 output reg pixel,output reg [24:0] filtered_mouse,
 output wire [5:0] catalog_index,
 output reg [1:0] media_cmd,output reg media_drive,output reg [5:0] media_index,
 output reg menu_present,output reg menu_open
);
 `include "mac_menu_font.vh"
 `include "mac_about_logo.vh"
 reg [10:0] capture_x,capture_y;
 reg previous_h,previous_v;
 wire sample=previous_h && hactive && vactive && capture_x>=4 && capture_x<516 && capture_y<684;
 wire [9:0] px=10'(capture_x-4);
 wire [8:0] py=capture_y[9:1];
 reg [9:0] top_white,bottom_white,rule_black,ink;
 reg [1:0] seen_frames,absent_frames;
 wire valid_bar=top_white>340 && bottom_white>340 && rule_black>475 && ink>5 && ink<170;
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
 reg [3:0] load_row;
 reg [215:0] labels[0:11];reg [4:0] lengths[0:11];reg [1:0] mounted[0:11];
 wire [6:0] scan_index=7'(page)*12+{3'b0,load_row};
 assign catalog_index=scan_index[5:0];
 reg mouse_toggle,last_button,owned,help_open,waiting_ack;
 reg [2:0] message;
 wire title_hit=cursor_x>=448 && cursor_x<506 && cursor_y<19;
 wire panel_hit=cursor_x>=268 && cursor_x<508 && cursor_y>=20 && cursor_y<324;
 wire [15:0] selected_row=(cursor_y-22)/20;
 wire event_now=mouse_in[24]!=mouse_toggle;
 wire press=event_now && mouse_in[0] && !last_button;
 wire release_button=event_now && !mouse_in[0] && last_button;
 wire capture_press=menu_present && (menu_open || help_open || title_hit);
 wire [6:0] selected_index=7'(page)*12+7'(selected_row);
 integer n;
 always @(posedge clk)begin
  if(reset)begin
   capture_x<=0;capture_y<=0;previous_h<=0;previous_v<=0;
   top_white<=0;bottom_white<=0;rule_black<=0;ink<=0;seen_frames<=0;absent_frames<=0;menu_present<=0;
   page<=0;load_row<=0;mouse_toggle<=0;last_button<=0;owned<=0;help_open<=0;menu_open<=0;
   filtered_mouse<=0;media_cmd<=0;media_drive<=0;media_index<=0;waiting_ack<=0;message<=0;
   for(n=0;n<12;n=n+1)begin labels[n]<=0;lengths[n]<=0;mounted[n]<=0;end
  end else begin
   previous_h<=hactive;previous_v<=vactive;
   if(vactive && !previous_v)begin capture_y<=0;top_white<=0;bottom_white<=0;rule_black<=0;ink<=0;end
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
   end
   if(!vactive && previous_v)begin
    if(valid_bar)begin absent_frames<=0;if(seen_frames<2)seen_frames<=seen_frames+1'b1;if(seen_frames>=1)menu_present<=1;end
    else begin seen_frames<=0;if(absent_frames<3)absent_frames<=absent_frames+1'b1;if(absent_frames>=2)menu_present<=0;end
   end
   mounted[load_row]<=scan_index<catalog_count ? catalog_mounted : 2'b0;
   labels[load_row]<=scan_index<catalog_count ? catalog_label : 216'd0;
   lengths[load_row]<=scan_index<catalog_count ? catalog_label_length : 5'd0;
   load_row<=load_row==11 ? 0 : load_row+1'b1;
   if(!menu_present)begin menu_open<=0;help_open<=0;end
   if(media_cmd!=0 && media_ready)begin media_cmd<=0;waiting_ack<=1;end
   if(media_done && waiting_ack)begin waiting_ack<=0;message<=storage_error ? 3 : 0;if(!storage_error)menu_open<=0;end
   if(event_now)begin
    mouse_toggle<=mouse_in[24];last_button<=mouse_in[0];
    // Relative motion stays unmodified, preserving actual ROM cursor tracking.
    filtered_mouse<={~filtered_mouse[24],mouse_in[23:1],(owned || (press && capture_press)) ? 1'b0 : mouse_in[0]};
   end
   if(press && capture_press)begin
    owned<=1;
    if(help_open)begin if(cursor_x>=88 && cursor_x<102 && cursor_y>=77 && cursor_y<91)help_open<=0;end
    else if(title_hit)begin menu_open<=!menu_open;message<=0;end
    else if(!panel_hit)menu_open<=0;
   end
   if(release_button && owned)begin
    owned<=0;
    if(menu_open && panel_hit && media_cmd==0 && !waiting_ack)begin
     if(cursor_y>=22 && cursor_y<262 && selected_index<catalog_count)begin
      if(mounted[selected_row[3:0]]!=0)message<=4;
      else if(media_inserted==3)message<=1;
      else begin media_index<=selected_index[5:0];media_drive<=media_inserted[0];media_cmd<=2;message<=2;end
     end else if(cursor_y>=262 && cursor_y<282)begin
      if(cursor_x<388 && page!=0)page<=page-1'b1;
      else if(cursor_x>=388 && (7'(page)+1)*12<catalog_count)page<=page+1'b1;
     end else if(cursor_y>=282 && cursor_y<302)begin menu_open<=0;help_open<=1;end
     else if(cursor_y>=302 && media_inserted==0)begin media_cmd<=1;media_drive<=0;media_index<=0;message<=2;end
    end
   end
  end
 end
 // Build one text bitmap sequentially. One font/advance lookup, not27 parallel
 // glyph ROMs. The synchronous next-pixel read keeps the original raster phase.
 (* ram_style="block" *) reg text_plane[0:175103];
 reg text_pixel,text_read_valid,text_ready,dirty;
 reg [2:0] render_state;
 reg [17:0] clear_address;
 reg last_open,last_help;reg [2:0] last_page;reg [2:0] last_message;
 reg [6:0] last_count;
 reg render_help,render_menu;
 reg [4:0] render_line,render_last,render_char;
 reg [215:0] render_text;
 reg [9:0] render_x,render_start_x;
 reg [8:0] render_y;
 reg [3:0] glyph_row,glyph_column;
 wire [7:0] render_character=render_text[215:208];
 wire [15:0] render_bits=menu_font_row(render_character,glyph_row);
 wire [4:0] render_advance=menu_font_advance(render_character);
 wire [17:0] render_address=18'(render_y+9'(glyph_row))*512+18'(render_x+10'(glyph_column));
 function automatic [215:0] line_text(input [4:0] line_number);
 integer q;
 begin
  case(line_number)
   0:line_text="Disks                      ";
   13:line_text="Previous          Next     ";
   14:line_text="Instructions / credits     ";
   15:case(message)
    1:line_text="Eject software disk first  ";
    2:line_text="Opening disk...            ";
    3:line_text="Disk operation failed      ";
    4:line_text="Already inserted           ";
    default:line_text="Rescan (eject both disks)  ";
   endcase
   16:line_text="Instructions / credits     ";
   17:line_text="Select a disk from Disks.  ";
   18:line_text="Quit app; File > Eject to  ";
   19:line_text="replace its software disk. ";
   20:line_text="Save inside the Macintosh. ";
   21:line_text="JMR FPGA integration.      ";
   22:line_text="Apple ROM, System, Chicago ";
   23:line_text="fx68k / MacPlus / MiSTer   ";
   24:line_text="github.com/jmrothberg/     ";
   25:line_text="Macintosh                  ";
   default:begin
    line_text=labels[line_number-1];
    for(q=0;q<27;q=q+1)if(q>=lengths[line_number-1])line_text[215-q*8 -: 8]=8'h20;
   end
  endcase
 end endfunction
 // Explicit single write port allows clear/render addresses to share BRAM.
 wire render_inside=render_x+10'(glyph_column)<render_start_x+228 && render_x+10'(glyph_column)<506 && render_y+9'(glyph_row)<342;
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
   last_open<=0;last_help<=0;last_page<=0;last_message<=0;last_count<=0;
   render_help<=0;render_menu<=0;render_line<=0;render_last<=0;render_char<=0;
   render_text<=0;render_x<=0;render_start_x<=0;render_y<=0;glyph_row<=0;glyph_column<=0;
  end else begin
   last_open<=menu_open;last_help<=help_open;last_page<=page;last_message<=message;last_count<=catalog_count;
   case(render_state)
    0:if(dirty)begin
     dirty<=0;text_ready<=0;clear_address<=0;render_state<=1;
     render_help<=help_open;render_menu<=menu_open;render_line<=0;render_last<=help_open?25:menu_open?15:0;
    end
    1:begin
     if(clear_address==175103)render_state<=2;else clear_address<=clear_address+1'b1;
    end
    2:begin
     render_text<=line_text(render_line);render_char<=0;glyph_row<=0;glyph_column<=0;
     if(render_line==0)begin render_x<=456;render_start_x<=456;render_y<=1;end
     else if(render_line<16)begin render_x<=278;render_start_x<=278;render_y<=9'(22+(32'(render_line)-1)*20);end
     else if(render_line==16)begin render_x<=110;render_start_x<=110;render_y<=76;end
     else begin render_x<=94;render_start_x<=94;render_y<=9'(108+(32'(render_line)-17)*20);end
     render_state<=3;
    end
    3:begin
     if(glyph_column+1>=render_advance || glyph_column==15)begin
      glyph_column<=0;
      if(glyph_row==14)begin
       glyph_row<=0;render_x<=render_x+10'(render_advance);render_text<={render_text[207:0],8'h20};
       if(render_char==26 || render_x+10'(render_advance)>=render_start_x+228 || render_x+10'(render_advance)>=506)begin
        if(render_line==render_last)begin text_ready<=1;render_state<=0;end
        else begin render_line<=render_line==0 && render_help ? 16 : render_line+1'b1;render_state<=2;end
       end else render_char<=render_char+1'b1;
      end else glyph_row<=glyph_row+1'b1;
     end else glyph_column<=glyph_column+1'b1;
    end
    default:render_state<=0;
   endcase
   if(last_open!=menu_open || last_help!=help_open || last_page!=page || last_message!=message || last_count!=catalog_count ||
      (scan_index<catalog_count && labels[load_row]!=catalog_label))dirty<=1;
  end
 end
 reg overlay,selected;
 reg [15:0] arrow_data,arrow_mask;
 integer ax,ay,row;
 always @*begin
  pixel=raw_pixel;overlay=0;selected=0;arrow_data=0;arrow_mask=0;ax=0;ay=0;row=0;
  if(sample && menu_present)begin
   if(about_visible && px>=161 && px<351 && py>=91 && py<186)begin
    overlay=1;pixel=!logo_bits[189-(px-161)];
   end
   if(px>=448 && px<506 && py<19)begin overlay=1;selected=menu_open;pixel=!selected;end
   if(menu_open && px>=268 && px<508 && py>=20 && py<324)begin
    overlay=1;pixel=1;
    if(px==268 || px==507 || py==20 || py==323)pixel=0;
    if(py>=22 && py<262)begin
     row=(32'(py)-22)/20;
     selected=panel_hit && cursor_y>=22 && cursor_y<262 && 32'(selected_row)==row && (32'(page)*12+row)<32'(catalog_count);
    end
    if(selected && px>268 && px<507)pixel=0;
    if(py>=22 && py<262 && mounted[row]!=0 &&
       ((px==271 && (py-22)%20==8) || (px==272 && (py-22)%20==9) ||
        (px==273 && (py-22)%20==10) || (px==274 && (py-22)%20==9) ||
        (px==275 && (py-22)%20==8) || (px==276 && (py-22)%20==7)))pixel=selected;

   end
   if(help_open && px>=80 && px<432 && py>=70 && py<312)begin
    overlay=1;pixel=1;
    if(px==80 || px==431 || py==70 || py==311 || py==98)pixel=0;
    if(px>=88 && px<=101 && py>=77 && py<=90 && (px==88 || px==101 || py==77 || py==90))pixel=0;
   end
   if(overlay && text_ready && text_read_valid && text_pixel)pixel=selected ? 1'b1 : 1'b0;
   // Draw the original ROM arrow only where our overlay covered guest pixels.
   ax=32'(px)-32'(cursor_x)+1;ay=32'(py)-32'(cursor_y)+1;
   if(overlay && ax>=0 && ax<16 && ay>=0 && ay<16)begin
    arrow_data=menu_arrow_data(4'(ay));arrow_mask=menu_arrow_mask(4'(ay));
    if(arrow_mask[15-ax])pixel=!arrow_data[15-ax];
   end
  end
 end
endmodule
