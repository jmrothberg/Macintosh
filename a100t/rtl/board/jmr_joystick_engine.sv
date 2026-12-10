// NEW: NULLLAB Mini-Joystick @ I2C 0x5A — PEEK-only raw bytes into RAM.
// Polls X/Y + 5 button state bytes (A/B/C/D + stick-press) every ~50 ms,
// then writes them plus JOY_STATUS (bit0 = I2C ack_ok) through the arbiter.
// No deadzone, no button reduction — BASIC reads PEEK(46295..46302).
// Device map from sister rtl/phys/jmr_i2c_joy.sv; 0x20 is stick-press (not
// a presence register — presence is this engine's ack_ok → JOY_STATUS bit0).
module jmr_joystick_engine #(
    parameter int CLK_HZ = 30_000_000
) (
    input  logic        clk,
    input  logic        rst_n,
`ifdef ASIC
    output logic        scl_oe,
    output logic        sda_oe,
    input  logic        scl_pad,
    input  logic        sda_pad,
`else
    inout  tri1         scl,
    inout  tri1         sda,
`endif
    output logic        mem_en,
    output logic        mem_we,
    output logic [15:0] mem_addr,
    output logic [7:0]  mem_wdata,
    input  logic        mem_gnt
);
    localparam logic [6:0] DEV = 7'h5A;
    localparam logic [7:0] REG_X     = 8'h10;
    localparam logic [7:0] REG_Y     = 8'h11;
    localparam logic [7:0] REG_PRESS = 8'h20; // sister REG_OK / stick-click
    localparam logic [7:0] REG_C     = 8'h21;
    localparam logic [7:0] REG_A     = 8'h22;
    localparam logic [7:0] REG_B     = 8'h23;
    localparam logic [7:0] REG_D     = 8'h24;

    localparam logic [15:0] IO_JOY_X      = 16'hB4D7;
    localparam logic [15:0] IO_JOY_Y      = 16'hB4D8;
    localparam logic [15:0] IO_JOY_A      = 16'hB4D9;
    localparam logic [15:0] IO_JOY_B      = 16'hB4DA;
    localparam logic [15:0] IO_JOY_C      = 16'hB4DB;
    localparam logic [15:0] IO_JOY_D      = 16'hB4DC;
    localparam logic [15:0] IO_JOY_PRESS  = 16'hB4DD;
    localparam logic [15:0] IO_JOY_STATUS = 16'hB4DE;

    localparam int WAIT_50MS = CLK_HZ / 20;

    logic        go, done, rd_ack;
    logic [7:0]  regn, rdata;
    jmr_i2c_master #(.CLK_HZ(CLK_HZ)) u_i2c (
        .clk(clk), .rst_n(rst_n),
`ifdef ASIC
        .scl_oe(scl_oe), .sda_oe(sda_oe),
        .scl_pad(scl_pad), .sda_pad(sda_pad),
`else
        .scl(scl), .sda(sda),
`endif
        .go(go), .dev(DEV), .regn(regn),
        .rdata(rdata), .done(done), .ack_ok(rd_ack)
    );

    typedef enum logic [2:0] {
        ST_GO, ST_WAIT, ST_LATCH, ST_WR, ST_PAUSE
    } st_t;
    st_t st;
    logic [2:0]  step;   // 0..6 device register index
    logic [2:0]  wr_i;   // 0..7 RAM publish index
    logic [23:0] pause;
    logic        batch_ok;
    logic [7:0]  vx, vy, va, vb, vc, vd, vpress;
    logic [7:0]  pub [0:7];

    always_comb begin
        unique case (step)
            3'd0: regn = REG_X;
            3'd1: regn = REG_Y;
            3'd2: regn = REG_PRESS;
            3'd3: regn = REG_C;
            3'd4: regn = REG_A;
            3'd5: regn = REG_B;
            default: regn = REG_D;
        endcase
    end

    always_comb begin
        unique case (wr_i)
            3'd0: begin mem_addr = IO_JOY_X;      mem_wdata = pub[0]; end
            3'd1: begin mem_addr = IO_JOY_Y;      mem_wdata = pub[1]; end
            3'd2: begin mem_addr = IO_JOY_A;      mem_wdata = pub[2]; end
            3'd3: begin mem_addr = IO_JOY_B;      mem_wdata = pub[3]; end
            3'd4: begin mem_addr = IO_JOY_C;      mem_wdata = pub[4]; end
            3'd5: begin mem_addr = IO_JOY_D;      mem_wdata = pub[5]; end
            3'd6: begin mem_addr = IO_JOY_PRESS;  mem_wdata = pub[6]; end
            default: begin mem_addr = IO_JOY_STATUS; mem_wdata = pub[7]; end
        endcase
        mem_en = (st == ST_WR);
        mem_we = (st == ST_WR);
    end

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st <= ST_GO;
            step <= '0;
            wr_i <= '0;
            go <= 1'b0;
            pause <= '0;
            batch_ok <= 1'b1;
            vx <= 8'd128;
            vy <= 8'd128;
            va <= 8'd8;
            vb <= 8'd8;
            vc <= 8'd8;
            vd <= 8'd8;
            vpress <= 8'd8;
            pub[0] <= 8'd0;
            pub[1] <= 8'd0;
            pub[2] <= 8'd0;
            pub[3] <= 8'd0;
            pub[4] <= 8'd0;
            pub[5] <= 8'd0;
            pub[6] <= 8'd0;
            pub[7] <= 8'd0;
        end else begin
            go <= 1'b0;
            unique case (st)
                ST_GO: begin
                    go <= 1'b1;
                    st <= ST_WAIT;
                end
                ST_WAIT: if (done) st <= ST_LATCH;
                ST_LATCH: begin
                    if (!rd_ack) batch_ok <= 1'b0;
                    unique case (step)
                        3'd0: vx <= rdata;
                        3'd1: vy <= rdata;
                        3'd2: vpress <= rdata;
                        3'd3: vc <= rdata;
                        3'd4: va <= rdata;
                        3'd5: vb <= rdata;
                        default: vd <= rdata;
                    endcase
                    if (step == 3'd6 || !rd_ack) begin
                        // Full poll or first NACK: publish. NACK → zeros, not stale.
                        if (batch_ok && rd_ack) begin
                            pub[0] <= vx;
                            pub[1] <= vy;
                            pub[2] <= va;
                            pub[3] <= vb;
                            pub[4] <= vc;
                            pub[5] <= vd;
                            pub[6] <= vpress;
                            pub[7] <= 8'd1; // JOY_STATUS bit0
                            // last-step latch: vx/vy/... above take effect next
                            // cycle, so overlay the last rdata onto the right slot
                            unique case (step)
                                3'd0: pub[0] <= rdata;
                                3'd1: pub[1] <= rdata;
                                3'd2: pub[6] <= rdata;
                                3'd3: pub[4] <= rdata;
                                3'd4: pub[2] <= rdata;
                                3'd5: pub[3] <= rdata;
                                default: pub[5] <= rdata;
                            endcase
                        end else begin
                            pub[0] <= 8'd0;
                            pub[1] <= 8'd0;
                            pub[2] <= 8'd0;
                            pub[3] <= 8'd0;
                            pub[4] <= 8'd0;
                            pub[5] <= 8'd0;
                            pub[6] <= 8'd0;
                            pub[7] <= 8'd0;
                        end
                        step <= '0;
                        wr_i <= '0;
                        st <= ST_WR;
                    end else begin
                        step <= step + 3'd1;
                        st <= ST_GO;
                    end
                end
                ST_WR: if (mem_gnt) begin
                    if (wr_i == 3'd7) begin
                        wr_i <= '0;
                        pause <= WAIT_50MS[23:0];
                        batch_ok <= 1'b1;
                        st <= ST_PAUSE;
                    end else begin
                        wr_i <= wr_i + 3'd1;
                    end
                end
                ST_PAUSE: begin
                    if (pause != 0)
                        pause <= pause - 24'd1;
                    else
                        st <= ST_GO;
                end
                default: st <= ST_GO;
            endcase
        end
    end
endmodule
