// JMR C0 keyboard bridge: hardware state machines, no processor or instruction ROM.
// 25 MHz, PS/2 scan-set 2 receive-only, US ASCII, 115200 8N1 UART.
// External 5-V tolerant Schmitt buffers protect these 3.3-V pins.
module keyboard_bridge(
    input wire clk25, reset_n, ps2_data, ps2_clk,
    output wire uart_tx
);
    reg [2:0] cs=3'b111, ds=3'b111;
    reg [7:0] cf=8'hff;
    reg stable_clk=1, old_clk=1;
    reg [1:0] reset_sync=0;
    always @(posedge clk25 or negedge reset_n)
        if (!reset_n) reset_sync<=0; else reset_sync<={reset_sync[0],1'b1};
    wire rst=~reset_sync[1];
    always @(posedge clk25) begin
        cs<={cs[1:0],ps2_clk}; ds<={ds[1:0],ps2_data};
        cf<={cf[6:0],cs[2]};
        if (&cf) stable_clk<=1; else if (~|cf) stable_clk<=0;
        old_clk<=stable_clk;
    end
    wire falling=old_clk & ~stable_clk;
    reg [3:0] bitno=0;
    reg [8:0] frame=0;
    reg [15:0] timeout=0;
    reg [7:0] code=0;
    reg ready=0;
    always @(posedge clk25) begin
        ready<=0;
        if (rst) begin bitno<=0;timeout<=0;end
        else if (falling) begin
            timeout<=0;
            if (bitno==0) begin if (!ds[2]) bitno<=1;end
            else if (bitno<=9) begin frame[bitno-1]<=ds[2];bitno<=bitno+1'b1;end
            else begin
                bitno<=0;
                if (ds[2] && ^frame) begin code<=frame[7:0];ready<=1;end
            end
        end else if (bitno!=0) begin
            if (timeout==16'd49999) begin bitno<=0;timeout<=0;end
            else timeout<=timeout+1'b1;
        end
    end
    function [7:0] base(input [7:0] k);
        begin
            case(k)
              8'h1c:base="a";8'h32:base="b";8'h21:base="c";8'h23:base="d";
              8'h24:base="e";8'h2b:base="f";8'h34:base="g";8'h33:base="h";
              8'h43:base="i";8'h3b:base="j";8'h42:base="k";8'h4b:base="l";
              8'h3a:base="m";8'h31:base="n";8'h44:base="o";8'h4d:base="p";
              8'h15:base="q";8'h2d:base="r";8'h1b:base="s";8'h2c:base="t";
              8'h3c:base="u";8'h2a:base="v";8'h1d:base="w";8'h22:base="x";
              8'h35:base="y";8'h1a:base="z";
              8'h16:base="1";8'h1e:base="2";8'h26:base="3";8'h25:base="4";
              8'h2e:base="5";8'h36:base="6";8'h3d:base="7";8'h3e:base="8";
              8'h46:base="9";8'h45:base="0";
              8'h4e:base="-";8'h55:base="=";8'h54:base="[";8'h5b:base="]";
              8'h5d:base="\\";8'h4c:base=";";8'h52:base="'";8'h41:base=",";
              8'h49:base=".";8'h4a:base="/";8'h0e:base="`";
              8'h5a:base=13;8'h66:base=8;8'h29:base=32;8'h76:base=27;8'h0d:base=9;
              default:base=0;
            endcase
        end
    endfunction
    function [7:0] shifted(input [7:0] a);
        begin
            case(a)
              "1":shifted="!";"2":shifted="@";"3":shifted="#";"4":shifted="$";
              "5":shifted="%";"6":shifted="^";"7":shifted="&";"8":shifted="*";
              "9":shifted="(";"0":shifted=")";"-":shifted="_";"=":shifted="+";
              "[":shifted="{";"]":shifted="}";"\\":shifted="|";";":shifted=":";
              "'":shifted="\"";",":shifted="<";".":shifted=">";"/":shifted="?";"`":shifted="~";
              default:shifted=a;
            endcase
        end
    endfunction
    reg release_key=0,extended=0,left_shift=0,right_shift=0,caps=0,caps_down=0;
    reg left_ctrl=0,right_ctrl=0;
    reg [2:0] pause_skip=0;
    reg [7:0] data=0;
    reg send=0;
    wire shift=left_shift|right_shift;
    wire [7:0] a=base(code);
    wire letter=a>="a" && a<="z";
    always @(posedge clk25) begin
        send<=0;
        if(rst) begin
            release_key<=0;extended<=0;left_shift<=0;right_shift<=0;
            caps<=0;caps_down<=0;left_ctrl<=0;right_ctrl<=0;pause_skip<=0;
        end else if(ready) begin
            if(pause_skip!=0) pause_skip<=pause_skip-1'b1;
            else if(code==8'he1) begin pause_skip<=7;release_key<=0;extended<=0;end
            else if(code==8'he0) extended<=1;
            else if(code==8'hf0) release_key<=1;
            else begin
                release_key<=0;extended<=0;
                if(!extended && code==8'h12) left_shift<=~release_key;
                else if(!extended && code==8'h59) right_shift<=~release_key;
                else if(code==8'h14) begin
                    if(extended) right_ctrl<=~release_key;else left_ctrl<=~release_key;
                end else if(!extended && code==8'h58) begin
                    caps_down<=~release_key;
                    if(!release_key && !caps_down) caps<=~caps;
                end else if(!release_key) begin
                    if(extended) begin
                        case(code)
                          8'h6b:begin data<=8'h11;send<=1;end
                          8'h74:begin data<=8'h12;send<=1;end
                          8'h75:begin data<=8'h13;send<=1;end
                          8'h72:begin data<=8'h14;send<=1;end
                          8'h5a:begin data<=13;send<=1;end
                          default:;
                        endcase
                    end else if(a!=0) begin
                        send<=1;
                        if(letter && (left_ctrl|right_ctrl)) data<=a & 8'h1f;
                        else if(letter && (shift^caps)) data<=a & 8'hdf;
                        else data<=shift?shifted(a):a;
                    end
                end
            end
        end
    end
    // 25e6/217 = 115207.37 baud (+0.0064%). 87 us frame vs >=660 us PS/2 frame.
    reg [9:0] tx_shift=10'h3ff;
    reg [7:0] baud_count=0;
    reg [3:0] remaining=0;
    assign uart_tx=tx_shift[0];
    always @(posedge clk25) begin
        if(rst) begin tx_shift<=10'h3ff;remaining<=0;baud_count<=0;end
        else if(remaining==0) begin
            if(send) begin tx_shift<={1'b1,data,1'b0};remaining<=10;baud_count<=216;end
        end else if(baud_count==0) begin
            tx_shift<={1'b1,tx_shift[9:1]};remaining<=remaining-1'b1;baud_count<=216;
        end else baud_count<=baud_count-1'b1;
    end
endmodule
