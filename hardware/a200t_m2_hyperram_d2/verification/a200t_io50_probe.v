// Pin-level 50 MHz timing/placement probe, not a functional RAM controller.
// Memory held reset and deselected: never program as an application.
module a200t_io50_probe(input wire SYS_CLK,inout wire [7:0] HR_DQ,
 inout wire HR_RWDS,output wire HR_CK_P_SRC,HR_CK_N_SRC,HR_CS_N,HR_RESET_N);
 wire ib,clk25,fbraw,fb,txraw,ckraw,ref200raw,txclk,ckclk,ref200,rxclk,locked;
 IBUF ibuf(.I(SYS_CLK),.O(ib));BUFG bin(.I(ib),.O(clk25));
 MMCME2_BASE #(.CLKIN1_PERIOD(40.0),.CLKFBOUT_MULT_F(40.0),.DIVCLK_DIVIDE(1),
 .CLKOUT0_DIVIDE_F(20.0),.CLKOUT1_DIVIDE(20),.CLKOUT1_PHASE(90.0),
 .CLKOUT2_DIVIDE(5)) mmcm(.CLKIN1(clk25),.CLKFBIN(fb),.CLKFBOUT(fbraw),
 .CLKOUT0(txraw),.CLKOUT1(ckraw),.CLKOUT2(ref200raw),.LOCKED(locked),.RST(1'b0),.PWRDWN(1'b0));
 BUFG bfb(.I(fbraw),.O(fb));BUFG btx(.I(txraw),.O(txclk));BUFG bck(.I(ckraw),.O(ckclk));BUFG bref200(.I(ref200raw),.O(ref200));
 reg [7:0] tx=1;reg [5:0] guard=0;wire [7:0] q1,q2;wire r1=0,r2=0;
 (* ASYNC_REG="TRUE" *) reg rx_meta=0,rx_sync=0;
 always @(posedge txclk)begin rx_meta<=(^q1)^(^q2);rx_sync<=rx_meta;end
 always @(posedge txclk) begin guard<=guard+1'b1;tx<={tx[6:0],tx[7]^tx[5]^tx[4]^tx[3]^rx_sync};end
 wire direction_z=guard[5];wire clock_enable=(guard[4:0]>=2)&&(guard[4:0]<30);
 genvar k;generate for(k=0;k<8;k=k+1)begin:io
 wire din,dout;
 ODDR #(.DDR_CLK_EDGE("SAME_EDGE")) od(.Q(dout),.C(txclk),.CE(1'b1),.D1(tx[k]),.D2(tx[(k+1)%8]),.R(1'b0),.S(1'b0));
 IOBUF bufio(.IO(HR_DQ[k]),.I(dout),.O(din),.T(direction_z));
 IDDR #(.DDR_CLK_EDGE("OPPOSITE_EDGE")) id(.Q1(q1[k]),.Q2(q2[k]),.C(rxclk),.CE(1'b1),.D(din),.R(1'b0),.S(1'b0));
 end endgenerate
 wire ri,ro;
 ODDR #(.DDR_CLK_EDGE("SAME_EDGE")) odr(.Q(ro),.C(txclk),.CE(1'b1),.D1(tx[2]),.D2(tx[3]),.R(1'b0),.S(1'b0));
 IOBUF rb(.IO(HR_RWDS),.I(ro),.O(ri),.T(direction_z));
 wire delayed_rwds;
 (* IODELAY_GROUP="HR_READ" *) IDELAYCTRL idctrl(.REFCLK(ref200),.RST(!locked),.RDY());
 (* IODELAY_GROUP="HR_READ" *) IDELAYE2 #(.DELAY_SRC("IDATAIN"),.IDELAY_TYPE("FIXED"),.IDELAY_VALUE(26),.HIGH_PERFORMANCE_MODE("TRUE"),.REFCLK_FREQUENCY(200.0),.SIGNAL_PATTERN("CLOCK")) rdly(.IDATAIN(ri),.DATAIN(1'b0),.DATAOUT(delayed_rwds),.C(1'b0),.CE(1'b0),.INC(1'b0),.LD(1'b0),.LDPIPEEN(1'b0),.REGRST(1'b0),.CINVCTRL(1'b0),.CNTVALUEIN(5'b0),.CNTVALUEOUT());
 BUFIO readbuf(.I(delayed_rwds),.O(rxclk));
 ODDR #(.DDR_CLK_EDGE("SAME_EDGE")) ckP(.Q(HR_CK_P_SRC),.C(ckclk),.CE(1'b1),.D1(clock_enable),.D2(1'b0),.R(!locked),.S(1'b0));
 ODDR #(.DDR_CLK_EDGE("SAME_EDGE")) ckN(.Q(HR_CK_N_SRC),.C(ckclk),.CE(1'b1),.D1(!clock_enable),.D2(1'b1),.R(1'b0),.S(!locked));
 assign HR_CS_N=1'b1;assign HR_RESET_N=1'b0;
endmodule
