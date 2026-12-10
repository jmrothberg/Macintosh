`timescale 1ps/1ps
// Protocol test using the manufacturer's behavioral bus master, not FPGA RTL.
// All read comparisons reject X/Z. No backdoor RAM writes or forced results.
module a200t_ram50_tb;
  hbram_ctrl ctrl();
  initial #1 $display("MODEL_ADDRESS_BITS top=%0d bottom=%0d",ctrl.dut.top.HiAddrBit,ctrl.dut.bottom.HiAddrBit);
  integer failures=0, checks=0, transactions=0;
  integer a, k, seed;
  reg [31:0] addresses[0:9];
  reg [15:0] got, expected;
  time selected_at, max_selected=0;
  always @(negedge ctrl.CSNeg) selected_at=$time;
  always @(posedge ctrl.CSNeg) if ($time>0) begin
    if ($time-selected_at>max_selected) max_selected=$time-selected_at;
    if ($time-selected_at>4000000) $fatal(1,"CS low exceeds industrial 4 us limit");
  end
  function [15:0] pattern(input integer bank, input integer word_index,
                           input integer iteration);
    pattern = (16'hA5C3 ^ (bank*16'h1937) ^ (word_index*16'h070B))
              ^ (iteration ? 16'hFFFF : 16'h0000);
  endfunction
  task ca(input bit reading, input bit registers, input [31:0] address);
    begin
      ctrl.buffer[0]={reading,registers,1'b1,address[31:27]};
      ctrl.buffer[1]=address[26:19]; ctrl.buffer[2]=address[18:11];
      ctrl.buffer[3]=address[10:3]; ctrl.buffer[4]=0;
      ctrl.buffer[5]={5'b0,address[2:0]};
    end
  endtask
  task transact;
    begin
      ctrl.start=1;
      @(posedge ctrl.CSNeg);
      transactions=transactions+1;
      #100000; // 100 ns CS-high recovery, longer than tRWR=35 ns.
    end
  endtask
  task compare(input [15:0] observed, input [15:0] wanted,
               input [31:0] address);
    begin
      checks=checks+1;
      if(observed !== wanted) begin
        if(failures<12) $display("MISMATCH address=%08x got=%04x expected=%04x",address,observed,wanted);
        failures=failures+1;
      end
    end
  endtask
  task read_register(input [31:0] address, output [15:0] value);
    begin
      ca(1,1,address); ctrl.end_count=4+ctrl.latency+2;
      ctrl.read_buffer[0]=8'hxx; ctrl.read_buffer[1]=8'hxx;
      transact(); value={ctrl.read_buffer[0],ctrl.read_buffer[1]};
    end
  endtask
  task write_register(input [31:0] address, input [15:0] value);
    begin
      ca(0,1,address); ctrl.end_count=8;
      ctrl.buffer[6]=value[15:8]; ctrl.buffer[7]=value[7:0];
      transact();
    end
  endtask
  initial begin
    #1000000000; $fatal(1,"Simulation watchdog: no complete result");
  end
  time last_dq_change=0,last_ck_edge=0,last_cs_rise=0;
  integer input_setup_checks=0,input_hold_checks=0;
  reg [7:0] previous_master=8'hzz;
  always @(ctrl.Dout_tmp) begin
    if(!ctrl.CSNeg && previous_master!==8'hzz && ctrl.Dout_tmp!==8'hzz && $time-last_ck_edge<500)
      $fatal(1,"Independent master DQ hold check failed");
    if(!ctrl.CSNeg && previous_master!==8'hzz && ctrl.Dout_tmp!==8'hzz) input_hold_checks++;
    previous_master=ctrl.Dout_tmp;last_dq_change=$time;
  end
  always @(ctrl.hb_clk) begin
    if(!ctrl.CSNeg && ctrl.Dout_tmp!==8'hzz) begin
      if($time-last_dq_change<500) $fatal(1,"Independent master DQ setup check failed");
      input_setup_checks++;
    end
    last_ck_edge=$time;
  end
  always @(posedge ctrl.CSNeg) last_cs_rise=$time;
  always @(negedge ctrl.CSNeg) if($time>350000000 && $time-last_cs_rise<35000)
    $fatal(1,"CS-high recovery shorter than 35ns");
  initial begin
    addresses[0]=32'h0000000; addresses[1]=32'h0000010;
    addresses[2]=32'h0400000; addresses[3]=32'h07ffff0;
    addresses[4]=32'h0fffff0; addresses[5]=32'h1000000;
    addresses[6]=32'h1000010; addresses[7]=32'h1400000;
    addresses[8]=32'h17ffff0; addresses[9]=32'h1fffff0;
    ctrl.freq=10000; // half period in ps: 50 MHz CK, 100 MT/s.
    ctrl.tCSS=10000; ctrl.tCSH=10000;
`ifdef NEGATIVE_SETUP_TEST
    ctrl.tIS=100; // Deliberate invalid setup, independent monitor must reject.
`endif
    ctrl.reset_neg=0; #300001; ctrl.reset_neg=1;
    #350000000; // vendor power-up requirement is 150 us.
    read_register(32'h0000000,got); compare(got,16'h0F86,0);
    read_register(32'h1000000,got); compare(got,16'h4F86,32'h1000000);
    // Datasheet Table 6: register writes broadcast to both dies.
    // CR1[6]=0 selects differential clock; the A200T card routes CK and CK#.
    write_register(32'h0000801,16'hFF81);
    read_register(32'h0000801,got); compare(got,16'hFF81,32'h801);
    read_register(32'h1000801,got); compare(got,16'hFF81,32'h1000801);
    read_register(32'h0000800,got); compare(got,16'h8F2F,32'h800);
    read_register(32'h1000800,got); compare(got,16'h8F2F,32'h1000800);
    for(seed=0;seed<2;seed=seed+1) begin
      // Write all regions first, then read: mirrored/aliased dies cannot pass.
      for(a=0;a<10;a=a+1) begin
        ca(0,0,addresses[a]); ctrl.end_count=32+4+ctrl.latency;
        for(k=0;k<16;k=k+1) begin
          expected=pattern(a,k,seed);
          ctrl.buffer[4+ctrl.latency+2*k]=expected[15:8];
          ctrl.buffer[5+ctrl.latency+2*k]=expected[7:0];
        end
        transact();
      end
      for(a=0;a<10;a=a+1) begin
        ca(1,0,addresses[a]); ctrl.end_count=32+4+ctrl.latency;
        for(k=0;k<32;k=k+1) ctrl.read_buffer[k]=8'hxx;
        transact();
        for(k=0;k<16;k=k+1)
          compare({ctrl.read_buffer[2*k],ctrl.read_buffer[2*k+1]},
                  pattern(a,k,seed),addresses[a]+k);
      end
    end
    // Mask upper and lower bytes independently on BOTH dies, then read pins.
    for(a=0;a<2;a=a+1) begin
      ca(0,0,a ? 32'h1000000 : 0);ctrl.end_count=4+4+ctrl.latency;
      for(k=0;k<4;k=k+1) ctrl.buffer[4+ctrl.latency+k]=8'h3C;
      ctrl.byte_mask[4+ctrl.latency]=1;ctrl.byte_mask[5+ctrl.latency]=0;
      ctrl.byte_mask[6+ctrl.latency]=0;ctrl.byte_mask[7+ctrl.latency]=1;
      transact();
      for(k=0;k<4;k=k+1)ctrl.byte_mask[4+ctrl.latency+k]=0;
      ca(1,0,a ? 32'h1000000 : 0);ctrl.end_count=4+4+ctrl.latency;
      for(k=0;k<4;k=k+1)ctrl.read_buffer[k]=8'hxx;
      transact();expected=pattern(a ? 5 : 0,0,1);
      compare({ctrl.read_buffer[0],ctrl.read_buffer[1]},{expected[15:8],8'h3C},a ? 32'h1000000 : 0);
      expected=pattern(a ? 5 : 0,1,1);
      compare({ctrl.read_buffer[2],ctrl.read_buffer[3]},{8'h3C,expected[7:0]},a ? 32'h1000001 : 1);
    end
    // Walking-one address test: every one of the 25 word-address bits.
    // Write every location before reads so aliasing cannot pass by overwrite.
    for(a=0;a<25;a=a+1) begin
      ca(0,0,32'h1<<a);ctrl.end_count=2+4+ctrl.latency;
      expected=16'h71A3^(a*16'h0537);
      ctrl.buffer[4+ctrl.latency]=expected[15:8];ctrl.buffer[5+ctrl.latency]=expected[7:0];transact();
    end
    for(a=0;a<25;a=a+1) begin
      ca(1,0,32'h1<<a);ctrl.end_count=2+4+ctrl.latency;
      ctrl.read_buffer[0]=8'hxx;ctrl.read_buffer[1]=8'hxx;transact();
      compare({ctrl.read_buffer[0],ctrl.read_buffer[1]},16'h71A3^(a*16'h0537),32'h1<<a);
    end
    $display("PIN_TIMING_MONITORS setup_checks=%0d hold_checks=%0d",input_setup_checks,input_hold_checks);
    $display("RAM50_RESULT checks=%0d failures=%0d transactions=%0d max_cs_low_ps=%0t",checks,failures,transactions,max_selected);
    if(failures) $fatal(1,"RAM50 protocol checks failed");
    $display("RAM50_PROTOCOL_PASS"); $finish;
  end
endmodule
