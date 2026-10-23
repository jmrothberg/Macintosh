// Serialize complete 256-word sectors, independently of IWM read selection.
// Producers hold each request through ACK and then drop it before the next.
module mac_disk_write_mux(
 input wire clk,reset,read_drive,
 input wire req0,input wire [21:0] addr0,input wire [15:0] data0,output wire ack0,
 input wire req1,input wire [21:0] addr1,input wire [15:0] data1,output wire ack1,
 output wire cache_req,output wire [21:0] cache_addr,output wire [15:0] cache_data,
 output wire cache_drive,input wire cache_ack
);
 localparam IDLE=2'd0,TRANSFER=2'd1,WAIT_DROP=2'd2;
 reg [1:0] state;
 reg owner,final_word;
 reg [7:0] word_index;
 wire owner_req=owner ? req1 : req0;
 assign cache_drive=owner;
 assign cache_addr=owner ? addr1 : addr0;
 assign cache_data=owner ? data1 : data0;
 assign cache_req=!reset && state==TRANSFER && owner_req;
 assign ack0=cache_req && cache_ack && !owner;
 assign ack1=cache_req && cache_ack && owner;
 always @(posedge clk) begin
  if(reset) begin state<=IDLE;owner<=0;word_index<=0;final_word<=0;end
  else case(state)
   IDLE:if(req0 || req1) begin
    owner<=req0 && req1 ? read_drive : req1;
    word_index<=0;final_word<=0;state<=TRANSFER;
   end
   TRANSFER:if(owner_req && cache_ack) begin
    final_word<=word_index==255;
    if(word_index!=255) word_index<=word_index+1;
    state<=WAIT_DROP;
   end
   WAIT_DROP:if(!owner_req) begin
    if(final_word) state<=IDLE;
    else state<=TRANSFER;
   end
   default:state<=IDLE;
  endcase
 end
endmodule
