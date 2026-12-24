module tb;
logic clock=0,reset=1;
logic io_ctrl_aw_ready;
logic io_ctrl_aw_valid=0;
logic [24:0] io_ctrl_aw_bits_addr=0;
logic [7:0] io_ctrl_aw_bits_len=0;
logic [2:0] io_ctrl_aw_bits_size=0;
logic [1:0] io_ctrl_aw_bits_burst=0;
logic io_ctrl_aw_bits_lock=0;
logic [3:0] io_ctrl_aw_bits_cache=0;
logic [2:0] io_ctrl_aw_bits_prot=0;
logic [3:0] io_ctrl_aw_bits_qos=0;
logic [3:0] io_ctrl_aw_bits_region=0;
logic [11:0] io_ctrl_aw_bits_id=0;
logic io_ctrl_aw_bits_user=0;
logic io_ctrl_w_ready;
logic io_ctrl_w_valid=0;
logic [31:0] io_ctrl_w_bits_data=0;
logic io_ctrl_w_bits_last=0;
logic [11:0] io_ctrl_w_bits_id=0;
logic [3:0] io_ctrl_w_bits_strb=0;
logic io_ctrl_w_bits_user=0;
logic io_ctrl_b_ready=0;
logic io_ctrl_b_valid;
logic [1:0] io_ctrl_b_bits_resp;
logic [11:0] io_ctrl_b_bits_id;
logic io_ctrl_b_bits_user;
logic io_ctrl_ar_ready;
logic io_ctrl_ar_valid=0;
logic [24:0] io_ctrl_ar_bits_addr=0;
logic [7:0] io_ctrl_ar_bits_len=0;
logic [2:0] io_ctrl_ar_bits_size=0;
logic [1:0] io_ctrl_ar_bits_burst=0;
logic io_ctrl_ar_bits_lock=0;
logic [3:0] io_ctrl_ar_bits_cache=0;
logic [2:0] io_ctrl_ar_bits_prot=0;
logic [3:0] io_ctrl_ar_bits_qos=0;
logic [3:0] io_ctrl_ar_bits_region=0;
logic [11:0] io_ctrl_ar_bits_id=0;
logic io_ctrl_ar_bits_user=0;
logic io_ctrl_r_ready=0;
logic io_ctrl_r_valid;
logic [1:0] io_ctrl_r_bits_resp;
logic [31:0] io_ctrl_r_bits_data;
logic io_ctrl_r_bits_last;
logic [11:0] io_ctrl_r_bits_id;
logic io_ctrl_r_bits_user;
DRAMOrganizationProgrammingWidget sourceDUT(.clock(clock),.reset(reset),.io_ctrl_aw_ready(io_ctrl_aw_ready),.io_ctrl_aw_valid(io_ctrl_aw_valid),.io_ctrl_aw_bits_addr(io_ctrl_aw_bits_addr),.io_ctrl_aw_bits_len(io_ctrl_aw_bits_len),.io_ctrl_aw_bits_size(io_ctrl_aw_bits_size),.io_ctrl_aw_bits_burst(io_ctrl_aw_bits_burst),.io_ctrl_aw_bits_lock(io_ctrl_aw_bits_lock),.io_ctrl_aw_bits_cache(io_ctrl_aw_bits_cache),.io_ctrl_aw_bits_prot(io_ctrl_aw_bits_prot),.io_ctrl_aw_bits_qos(io_ctrl_aw_bits_qos),.io_ctrl_aw_bits_region(io_ctrl_aw_bits_region),.io_ctrl_aw_bits_id(io_ctrl_aw_bits_id),.io_ctrl_aw_bits_user(io_ctrl_aw_bits_user),.io_ctrl_w_ready(io_ctrl_w_ready),.io_ctrl_w_valid(io_ctrl_w_valid),.io_ctrl_w_bits_data(io_ctrl_w_bits_data),.io_ctrl_w_bits_last(io_ctrl_w_bits_last),.io_ctrl_w_bits_id(io_ctrl_w_bits_id),.io_ctrl_w_bits_strb(io_ctrl_w_bits_strb),.io_ctrl_w_bits_user(io_ctrl_w_bits_user),.io_ctrl_b_ready(io_ctrl_b_ready),.io_ctrl_b_valid(io_ctrl_b_valid),.io_ctrl_b_bits_resp(io_ctrl_b_bits_resp),.io_ctrl_b_bits_id(io_ctrl_b_bits_id),.io_ctrl_b_bits_user(io_ctrl_b_bits_user),.io_ctrl_ar_ready(io_ctrl_ar_ready),.io_ctrl_ar_valid(io_ctrl_ar_valid),.io_ctrl_ar_bits_addr(io_ctrl_ar_bits_addr),.io_ctrl_ar_bits_len(io_ctrl_ar_bits_len),.io_ctrl_ar_bits_size(io_ctrl_ar_bits_size),.io_ctrl_ar_bits_burst(io_ctrl_ar_bits_burst),.io_ctrl_ar_bits_lock(io_ctrl_ar_bits_lock),.io_ctrl_ar_bits_cache(io_ctrl_ar_bits_cache),.io_ctrl_ar_bits_prot(io_ctrl_ar_bits_prot),.io_ctrl_ar_bits_qos(io_ctrl_ar_bits_qos),.io_ctrl_ar_bits_region(io_ctrl_ar_bits_region),.io_ctrl_ar_bits_id(io_ctrl_ar_bits_id),.io_ctrl_ar_bits_user(io_ctrl_ar_bits_user),.io_ctrl_r_ready(io_ctrl_r_ready),.io_ctrl_r_valid(io_ctrl_r_valid),.io_ctrl_r_bits_resp(io_ctrl_r_bits_resp),.io_ctrl_r_bits_data(io_ctrl_r_bits_data),.io_ctrl_r_bits_last(io_ctrl_r_bits_last),.io_ctrl_r_bits_id(io_ctrl_r_bits_id),.io_ctrl_r_bits_user(io_ctrl_r_bits_user));
logic [31:0] expected[0:57];
int cycles=0,writes=0,zero_strobe_writes=0,reset_writes=0,reads=0;
int unsigned seed=32'hfcb68132;
function automatic int unsigned rnd();seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;endfunction
wire [6:0] n_timings_tAL;
wire [6:0] n_timings_tCAS;
wire [6:0] n_timings_tCMD;
wire [6:0] n_timings_tCWD;
wire [6:0] n_timings_tCCD;
wire [6:0] n_timings_tFAW;
wire [6:0] n_timings_tRAS;
wire [13:0] n_timings_tREFI;
wire [6:0] n_timings_tRC;
wire [6:0] n_timings_tRCD;
wire [9:0] n_timings_tRFC;
wire [6:0] n_timings_tRRD;
wire [6:0] n_timings_tRP;
wire [6:0] n_timings_tRTP;
wire [6:0] n_timings_tRTRS;
wire [6:0] n_timings_tWR;
wire [6:0] n_timings_tWTR;
wire [11:0] n_backendLatency;
wire n_openPagePolicy;
wire [24:0] n_rowAddrMask;
wire [31:0] n_rowAddrOffset;
wire [1:0] n_rankAddrMask;
wire [31:0] n_rankAddrOffset;
wire [2:0] n_bankAddrMask;
wire [31:0] n_bankAddrOffset;
wire n_relaxFunctionalModel;
wire n_mcr_read_0_valid;
wire [31:0] n_mcr_read_0_bits;
wire n_mcr_read_1_valid;
wire [31:0] n_mcr_read_1_bits;
wire n_mcr_read_2_valid;
wire [31:0] n_mcr_read_2_bits;
wire n_mcr_read_3_valid;
wire [31:0] n_mcr_read_3_bits;
wire n_mcr_read_4_valid;
wire [31:0] n_mcr_read_4_bits;
wire n_mcr_read_5_valid;
wire [31:0] n_mcr_read_5_bits;
wire n_mcr_read_6_valid;
wire [31:0] n_mcr_read_6_bits;
wire n_mcr_read_7_valid;
wire [31:0] n_mcr_read_7_bits;
wire n_mcr_read_8_valid;
wire [31:0] n_mcr_read_8_bits;
wire n_mcr_read_9_valid;
wire [31:0] n_mcr_read_9_bits;
wire n_mcr_read_10_valid;
wire [31:0] n_mcr_read_10_bits;
wire n_mcr_read_11_valid;
wire [31:0] n_mcr_read_11_bits;
wire n_mcr_read_12_valid;
wire [31:0] n_mcr_read_12_bits;
wire n_mcr_read_13_valid;
wire [31:0] n_mcr_read_13_bits;
wire n_mcr_read_14_valid;
wire [31:0] n_mcr_read_14_bits;
wire n_mcr_read_15_valid;
wire [31:0] n_mcr_read_15_bits;
wire n_mcr_read_16_valid;
wire [31:0] n_mcr_read_16_bits;
wire n_mcr_read_17_valid;
wire [31:0] n_mcr_read_17_bits;
wire n_mcr_read_18_valid;
wire [31:0] n_mcr_read_18_bits;
wire n_mcr_read_19_valid;
wire [31:0] n_mcr_read_19_bits;
wire n_mcr_read_20_valid;
wire [31:0] n_mcr_read_20_bits;
wire n_mcr_read_21_valid;
wire [31:0] n_mcr_read_21_bits;
wire n_mcr_read_22_valid;
wire [31:0] n_mcr_read_22_bits;
wire n_mcr_read_23_valid;
wire [31:0] n_mcr_read_23_bits;
wire n_mcr_read_24_valid;
wire [31:0] n_mcr_read_24_bits;
wire n_mcr_read_25_valid;
wire [31:0] n_mcr_read_25_bits;
wire n_mcr_read_26_valid;
wire [31:0] n_mcr_read_26_bits;
wire n_mcr_read_27_valid;
wire [31:0] n_mcr_read_27_bits;
wire n_mcr_read_28_valid;
wire [31:0] n_mcr_read_28_bits;
wire n_mcr_read_29_valid;
wire [31:0] n_mcr_read_29_bits;
wire n_mcr_read_30_valid;
wire [31:0] n_mcr_read_30_bits;
wire n_mcr_read_31_valid;
wire [31:0] n_mcr_read_31_bits;
wire n_mcr_read_32_valid;
wire [31:0] n_mcr_read_32_bits;
wire n_mcr_read_33_valid;
wire [31:0] n_mcr_read_33_bits;
wire n_mcr_read_34_valid;
wire [31:0] n_mcr_read_34_bits;
wire n_mcr_read_35_valid;
wire [31:0] n_mcr_read_35_bits;
wire n_mcr_read_36_valid;
wire [31:0] n_mcr_read_36_bits;
wire n_mcr_read_37_valid;
wire [31:0] n_mcr_read_37_bits;
wire n_mcr_read_38_valid;
wire [31:0] n_mcr_read_38_bits;
wire n_mcr_read_39_valid;
wire [31:0] n_mcr_read_39_bits;
wire n_mcr_read_40_valid;
wire [31:0] n_mcr_read_40_bits;
wire n_mcr_read_41_valid;
wire [31:0] n_mcr_read_41_bits;
wire n_mcr_read_42_valid;
wire [31:0] n_mcr_read_42_bits;
wire n_mcr_read_43_valid;
wire [31:0] n_mcr_read_43_bits;
wire n_mcr_read_44_valid;
wire [31:0] n_mcr_read_44_bits;
wire n_mcr_read_45_valid;
wire [31:0] n_mcr_read_45_bits;
wire n_mcr_read_46_valid;
wire [31:0] n_mcr_read_46_bits;
wire n_mcr_read_47_valid;
wire [31:0] n_mcr_read_47_bits;
wire n_mcr_read_48_valid;
wire [31:0] n_mcr_read_48_bits;
wire n_mcr_read_49_valid;
wire [31:0] n_mcr_read_49_bits;
wire n_mcr_read_50_valid;
wire [31:0] n_mcr_read_50_bits;
wire n_mcr_read_51_valid;
wire [31:0] n_mcr_read_51_bits;
wire n_mcr_read_52_valid;
wire [31:0] n_mcr_read_52_bits;
wire n_mcr_read_53_valid;
wire [31:0] n_mcr_read_53_bits;
wire n_mcr_read_54_valid;
wire [31:0] n_mcr_read_54_bits;
wire n_mcr_read_55_valid;
wire [31:0] n_mcr_read_55_bits;
wire n_mcr_read_56_valid;
wire [31:0] n_mcr_read_56_bits;
wire n_mcr_read_57_valid;
wire [31:0] n_mcr_read_57_bits;
wire n_mcr_write_0_ready;
wire n_mcr_write_1_ready;
wire n_mcr_write_2_ready;
wire n_mcr_write_3_ready;
wire n_mcr_write_4_ready;
wire n_mcr_write_5_ready;
wire n_mcr_write_6_ready;
wire n_mcr_write_7_ready;
wire n_mcr_write_8_ready;
wire n_mcr_write_9_ready;
wire n_mcr_write_10_ready;
wire n_mcr_write_11_ready;
wire n_mcr_write_12_ready;
wire n_mcr_write_13_ready;
wire n_mcr_write_14_ready;
wire n_mcr_write_15_ready;
wire n_mcr_write_16_ready;
wire n_mcr_write_17_ready;
wire n_mcr_write_18_ready;
wire n_mcr_write_19_ready;
wire n_mcr_write_20_ready;
wire n_mcr_write_21_ready;
wire n_mcr_write_22_ready;
wire n_mcr_write_23_ready;
wire n_mcr_write_24_ready;
wire n_mcr_write_25_ready;
wire n_mcr_write_26_ready;
wire n_mcr_write_27_ready;
wire n_mcr_write_28_ready;
wire n_mcr_write_29_ready;
wire n_mcr_write_30_ready;
wire n_mcr_write_31_ready;
wire n_mcr_write_32_ready;
wire n_mcr_write_33_ready;
wire n_mcr_write_34_ready;
wire n_mcr_write_35_ready;
wire n_mcr_write_36_ready;
wire n_mcr_write_37_ready;
wire n_mcr_write_38_ready;
wire n_mcr_write_39_ready;
wire n_mcr_write_40_ready;
wire n_mcr_write_41_ready;
wire n_mcr_write_42_ready;
wire n_mcr_write_43_ready;
wire n_mcr_write_44_ready;
wire n_mcr_write_45_ready;
wire n_mcr_write_46_ready;
wire n_mcr_write_47_ready;
wire n_mcr_write_48_ready;
wire n_mcr_write_49_ready;
wire n_mcr_write_50_ready;
wire n_mcr_write_51_ready;
wire n_mcr_write_52_ready;
wire n_mcr_write_53_ready;
wire n_mcr_write_54_ready;
wire n_mcr_write_55_ready;
wire n_mcr_write_56_ready;
wire n_mcr_write_57_ready;
GGFASEDFRFCFSMMIO nativeDUT(.clock(clock),.reset(reset),.rValid('0),.rReady('0),.bValid('0),.bReady('0),.rResp('0),.bResp('0),.rankPower_0_allPreCycles('0),.rankPower_0_numCASR('0),.rankPower_0_numCASW('0),.rankPower_0_numACT('0),.rankPower_1_allPreCycles('0),.rankPower_1_numCASR('0),.rankPower_1_numCASW('0),.rankPower_1_numACT('0),.rankPower_2_allPreCycles('0),.rankPower_2_numCASR('0),.rankPower_2_numCASW('0),.rankPower_2_numACT('0),.rankPower_3_allPreCycles('0),.rankPower_3_numCASR('0),.rankPower_3_numCASW('0),.rankPower_3_numACT('0),.timings_tAL(n_timings_tAL),.timings_tCAS(n_timings_tCAS),.timings_tCMD(n_timings_tCMD),.timings_tCWD(n_timings_tCWD),.timings_tCCD(n_timings_tCCD),.timings_tFAW(n_timings_tFAW),.timings_tRAS(n_timings_tRAS),.timings_tREFI(n_timings_tREFI),.timings_tRC(n_timings_tRC),.timings_tRCD(n_timings_tRCD),.timings_tRFC(n_timings_tRFC),.timings_tRRD(n_timings_tRRD),.timings_tRP(n_timings_tRP),.timings_tRTP(n_timings_tRTP),.timings_tRTRS(n_timings_tRTRS),.timings_tWR(n_timings_tWR),.timings_tWTR(n_timings_tWTR),.backendLatency(n_backendLatency),.openPagePolicy(n_openPagePolicy),.rowAddrMask(n_rowAddrMask),.rowAddrOffset(n_rowAddrOffset),.rankAddrMask(n_rankAddrMask),.rankAddrOffset(n_rankAddrOffset),.bankAddrMask(n_bankAddrMask),.bankAddrOffset(n_bankAddrOffset),.writeOutstandingHistogram_0('0),.writeOutstandingHistogram_1('0),.writeOutstandingHistogram_2('0),.writeOutstandingHistogram_3('0),.writeOutstandingHistogram_4('0),.readOutstandingHistogram_0('0),.readOutstandingHistogram_1('0),.readOutstandingHistogram_2('0),.readOutstandingHistogram_3('0),.readOutstandingHistogram_4('0),.totalWriteBeats('0),.totalReadBeats('0),.totalWrites('0),.totalReads('0),.relaxFunctionalModel(n_relaxFunctionalModel),.mcr_read_0_ready(io_ctrl_r_ready),.mcr_read_0_valid(n_mcr_read_0_valid),.mcr_read_0_bits(n_mcr_read_0_bits),.mcr_read_1_ready(io_ctrl_r_ready),.mcr_read_1_valid(n_mcr_read_1_valid),.mcr_read_1_bits(n_mcr_read_1_bits),.mcr_read_2_ready(io_ctrl_r_ready),.mcr_read_2_valid(n_mcr_read_2_valid),.mcr_read_2_bits(n_mcr_read_2_bits),.mcr_read_3_ready(io_ctrl_r_ready),.mcr_read_3_valid(n_mcr_read_3_valid),.mcr_read_3_bits(n_mcr_read_3_bits),.mcr_read_4_ready(io_ctrl_r_ready),.mcr_read_4_valid(n_mcr_read_4_valid),.mcr_read_4_bits(n_mcr_read_4_bits),.mcr_read_5_ready(io_ctrl_r_ready),.mcr_read_5_valid(n_mcr_read_5_valid),.mcr_read_5_bits(n_mcr_read_5_bits),.mcr_read_6_ready(io_ctrl_r_ready),.mcr_read_6_valid(n_mcr_read_6_valid),.mcr_read_6_bits(n_mcr_read_6_bits),.mcr_read_7_ready(io_ctrl_r_ready),.mcr_read_7_valid(n_mcr_read_7_valid),.mcr_read_7_bits(n_mcr_read_7_bits),.mcr_read_8_ready(io_ctrl_r_ready),.mcr_read_8_valid(n_mcr_read_8_valid),.mcr_read_8_bits(n_mcr_read_8_bits),.mcr_read_9_ready(io_ctrl_r_ready),.mcr_read_9_valid(n_mcr_read_9_valid),.mcr_read_9_bits(n_mcr_read_9_bits),.mcr_read_10_ready(io_ctrl_r_ready),.mcr_read_10_valid(n_mcr_read_10_valid),.mcr_read_10_bits(n_mcr_read_10_bits),.mcr_read_11_ready(io_ctrl_r_ready),.mcr_read_11_valid(n_mcr_read_11_valid),.mcr_read_11_bits(n_mcr_read_11_bits),.mcr_read_12_ready(io_ctrl_r_ready),.mcr_read_12_valid(n_mcr_read_12_valid),.mcr_read_12_bits(n_mcr_read_12_bits),.mcr_read_13_ready(io_ctrl_r_ready),.mcr_read_13_valid(n_mcr_read_13_valid),.mcr_read_13_bits(n_mcr_read_13_bits),.mcr_read_14_ready(io_ctrl_r_ready),.mcr_read_14_valid(n_mcr_read_14_valid),.mcr_read_14_bits(n_mcr_read_14_bits),.mcr_read_15_ready(io_ctrl_r_ready),.mcr_read_15_valid(n_mcr_read_15_valid),.mcr_read_15_bits(n_mcr_read_15_bits),.mcr_read_16_ready(io_ctrl_r_ready),.mcr_read_16_valid(n_mcr_read_16_valid),.mcr_read_16_bits(n_mcr_read_16_bits),.mcr_read_17_ready(io_ctrl_r_ready),.mcr_read_17_valid(n_mcr_read_17_valid),.mcr_read_17_bits(n_mcr_read_17_bits),.mcr_read_18_ready(io_ctrl_r_ready),.mcr_read_18_valid(n_mcr_read_18_valid),.mcr_read_18_bits(n_mcr_read_18_bits),.mcr_read_19_ready(io_ctrl_r_ready),.mcr_read_19_valid(n_mcr_read_19_valid),.mcr_read_19_bits(n_mcr_read_19_bits),.mcr_read_20_ready(io_ctrl_r_ready),.mcr_read_20_valid(n_mcr_read_20_valid),.mcr_read_20_bits(n_mcr_read_20_bits),.mcr_read_21_ready(io_ctrl_r_ready),.mcr_read_21_valid(n_mcr_read_21_valid),.mcr_read_21_bits(n_mcr_read_21_bits),.mcr_read_22_ready(io_ctrl_r_ready),.mcr_read_22_valid(n_mcr_read_22_valid),.mcr_read_22_bits(n_mcr_read_22_bits),.mcr_read_23_ready(io_ctrl_r_ready),.mcr_read_23_valid(n_mcr_read_23_valid),.mcr_read_23_bits(n_mcr_read_23_bits),.mcr_read_24_ready(io_ctrl_r_ready),.mcr_read_24_valid(n_mcr_read_24_valid),.mcr_read_24_bits(n_mcr_read_24_bits),.mcr_read_25_ready(io_ctrl_r_ready),.mcr_read_25_valid(n_mcr_read_25_valid),.mcr_read_25_bits(n_mcr_read_25_bits),.mcr_read_26_ready(io_ctrl_r_ready),.mcr_read_26_valid(n_mcr_read_26_valid),.mcr_read_26_bits(n_mcr_read_26_bits),.mcr_read_27_ready(io_ctrl_r_ready),.mcr_read_27_valid(n_mcr_read_27_valid),.mcr_read_27_bits(n_mcr_read_27_bits),.mcr_read_28_ready(io_ctrl_r_ready),.mcr_read_28_valid(n_mcr_read_28_valid),.mcr_read_28_bits(n_mcr_read_28_bits),.mcr_read_29_ready(io_ctrl_r_ready),.mcr_read_29_valid(n_mcr_read_29_valid),.mcr_read_29_bits(n_mcr_read_29_bits),.mcr_read_30_ready(io_ctrl_r_ready),.mcr_read_30_valid(n_mcr_read_30_valid),.mcr_read_30_bits(n_mcr_read_30_bits),.mcr_read_31_ready(io_ctrl_r_ready),.mcr_read_31_valid(n_mcr_read_31_valid),.mcr_read_31_bits(n_mcr_read_31_bits),.mcr_read_32_ready(io_ctrl_r_ready),.mcr_read_32_valid(n_mcr_read_32_valid),.mcr_read_32_bits(n_mcr_read_32_bits),.mcr_read_33_ready(io_ctrl_r_ready),.mcr_read_33_valid(n_mcr_read_33_valid),.mcr_read_33_bits(n_mcr_read_33_bits),.mcr_read_34_ready(io_ctrl_r_ready),.mcr_read_34_valid(n_mcr_read_34_valid),.mcr_read_34_bits(n_mcr_read_34_bits),.mcr_read_35_ready(io_ctrl_r_ready),.mcr_read_35_valid(n_mcr_read_35_valid),.mcr_read_35_bits(n_mcr_read_35_bits),.mcr_read_36_ready(io_ctrl_r_ready),.mcr_read_36_valid(n_mcr_read_36_valid),.mcr_read_36_bits(n_mcr_read_36_bits),.mcr_read_37_ready(io_ctrl_r_ready),.mcr_read_37_valid(n_mcr_read_37_valid),.mcr_read_37_bits(n_mcr_read_37_bits),.mcr_read_38_ready(io_ctrl_r_ready),.mcr_read_38_valid(n_mcr_read_38_valid),.mcr_read_38_bits(n_mcr_read_38_bits),.mcr_read_39_ready(io_ctrl_r_ready),.mcr_read_39_valid(n_mcr_read_39_valid),.mcr_read_39_bits(n_mcr_read_39_bits),.mcr_read_40_ready(io_ctrl_r_ready),.mcr_read_40_valid(n_mcr_read_40_valid),.mcr_read_40_bits(n_mcr_read_40_bits),.mcr_read_41_ready(io_ctrl_r_ready),.mcr_read_41_valid(n_mcr_read_41_valid),.mcr_read_41_bits(n_mcr_read_41_bits),.mcr_read_42_ready(io_ctrl_r_ready),.mcr_read_42_valid(n_mcr_read_42_valid),.mcr_read_42_bits(n_mcr_read_42_bits),.mcr_read_43_ready(io_ctrl_r_ready),.mcr_read_43_valid(n_mcr_read_43_valid),.mcr_read_43_bits(n_mcr_read_43_bits),.mcr_read_44_ready(io_ctrl_r_ready),.mcr_read_44_valid(n_mcr_read_44_valid),.mcr_read_44_bits(n_mcr_read_44_bits),.mcr_read_45_ready(io_ctrl_r_ready),.mcr_read_45_valid(n_mcr_read_45_valid),.mcr_read_45_bits(n_mcr_read_45_bits),.mcr_read_46_ready(io_ctrl_r_ready),.mcr_read_46_valid(n_mcr_read_46_valid),.mcr_read_46_bits(n_mcr_read_46_bits),.mcr_read_47_ready(io_ctrl_r_ready),.mcr_read_47_valid(n_mcr_read_47_valid),.mcr_read_47_bits(n_mcr_read_47_bits),.mcr_read_48_ready(io_ctrl_r_ready),.mcr_read_48_valid(n_mcr_read_48_valid),.mcr_read_48_bits(n_mcr_read_48_bits),.mcr_read_49_ready(io_ctrl_r_ready),.mcr_read_49_valid(n_mcr_read_49_valid),.mcr_read_49_bits(n_mcr_read_49_bits),.mcr_read_50_ready(io_ctrl_r_ready),.mcr_read_50_valid(n_mcr_read_50_valid),.mcr_read_50_bits(n_mcr_read_50_bits),.mcr_read_51_ready(io_ctrl_r_ready),.mcr_read_51_valid(n_mcr_read_51_valid),.mcr_read_51_bits(n_mcr_read_51_bits),.mcr_read_52_ready(io_ctrl_r_ready),.mcr_read_52_valid(n_mcr_read_52_valid),.mcr_read_52_bits(n_mcr_read_52_bits),.mcr_read_53_ready(io_ctrl_r_ready),.mcr_read_53_valid(n_mcr_read_53_valid),.mcr_read_53_bits(n_mcr_read_53_bits),.mcr_read_54_ready(io_ctrl_r_ready),.mcr_read_54_valid(n_mcr_read_54_valid),.mcr_read_54_bits(n_mcr_read_54_bits),.mcr_read_55_ready(io_ctrl_r_ready),.mcr_read_55_valid(n_mcr_read_55_valid),.mcr_read_55_bits(n_mcr_read_55_bits),.mcr_read_56_ready(io_ctrl_r_ready),.mcr_read_56_valid(n_mcr_read_56_valid),.mcr_read_56_bits(n_mcr_read_56_bits),.mcr_read_57_ready(io_ctrl_r_ready),.mcr_read_57_valid(n_mcr_read_57_valid),.mcr_read_57_bits(n_mcr_read_57_bits),.mcr_write_0_ready(n_mcr_write_0_ready),.mcr_write_0_valid('0),.mcr_write_0_bits('0),.mcr_write_1_ready(n_mcr_write_1_ready),.mcr_write_1_valid('0),.mcr_write_1_bits('0),.mcr_write_2_ready(n_mcr_write_2_ready),.mcr_write_2_valid('0),.mcr_write_2_bits('0),.mcr_write_3_ready(n_mcr_write_3_ready),.mcr_write_3_valid('0),.mcr_write_3_bits('0),.mcr_write_4_ready(n_mcr_write_4_ready),.mcr_write_4_valid('0),.mcr_write_4_bits('0),.mcr_write_5_ready(n_mcr_write_5_ready),.mcr_write_5_valid('0),.mcr_write_5_bits('0),.mcr_write_6_ready(n_mcr_write_6_ready),.mcr_write_6_valid('0),.mcr_write_6_bits('0),.mcr_write_7_ready(n_mcr_write_7_ready),.mcr_write_7_valid('0),.mcr_write_7_bits('0),.mcr_write_8_ready(n_mcr_write_8_ready),.mcr_write_8_valid('0),.mcr_write_8_bits('0),.mcr_write_9_ready(n_mcr_write_9_ready),.mcr_write_9_valid('0),.mcr_write_9_bits('0),.mcr_write_10_ready(n_mcr_write_10_ready),.mcr_write_10_valid('0),.mcr_write_10_bits('0),.mcr_write_11_ready(n_mcr_write_11_ready),.mcr_write_11_valid('0),.mcr_write_11_bits('0),.mcr_write_12_ready(n_mcr_write_12_ready),.mcr_write_12_valid('0),.mcr_write_12_bits('0),.mcr_write_13_ready(n_mcr_write_13_ready),.mcr_write_13_valid('0),.mcr_write_13_bits('0),.mcr_write_14_ready(n_mcr_write_14_ready),.mcr_write_14_valid('0),.mcr_write_14_bits('0),.mcr_write_15_ready(n_mcr_write_15_ready),.mcr_write_15_valid('0),.mcr_write_15_bits('0),.mcr_write_16_ready(n_mcr_write_16_ready),.mcr_write_16_valid(sourceDUT.crFile_io_mcr_write_16_valid),.mcr_write_16_bits(sourceDUT.crFile_io_mcr_write_16_bits),.mcr_write_17_ready(n_mcr_write_17_ready),.mcr_write_17_valid(sourceDUT.crFile_io_mcr_write_17_valid),.mcr_write_17_bits(sourceDUT.crFile_io_mcr_write_17_bits),.mcr_write_18_ready(n_mcr_write_18_ready),.mcr_write_18_valid(sourceDUT.crFile_io_mcr_write_18_valid),.mcr_write_18_bits(sourceDUT.crFile_io_mcr_write_18_bits),.mcr_write_19_ready(n_mcr_write_19_ready),.mcr_write_19_valid(sourceDUT.crFile_io_mcr_write_19_valid),.mcr_write_19_bits(sourceDUT.crFile_io_mcr_write_19_bits),.mcr_write_20_ready(n_mcr_write_20_ready),.mcr_write_20_valid(sourceDUT.crFile_io_mcr_write_20_valid),.mcr_write_20_bits(sourceDUT.crFile_io_mcr_write_20_bits),.mcr_write_21_ready(n_mcr_write_21_ready),.mcr_write_21_valid(sourceDUT.crFile_io_mcr_write_21_valid),.mcr_write_21_bits(sourceDUT.crFile_io_mcr_write_21_bits),.mcr_write_22_ready(n_mcr_write_22_ready),.mcr_write_22_valid(sourceDUT.crFile_io_mcr_write_22_valid),.mcr_write_22_bits(sourceDUT.crFile_io_mcr_write_22_bits),.mcr_write_23_ready(n_mcr_write_23_ready),.mcr_write_23_valid(sourceDUT.crFile_io_mcr_write_23_valid),.mcr_write_23_bits(sourceDUT.crFile_io_mcr_write_23_bits),.mcr_write_24_ready(n_mcr_write_24_ready),.mcr_write_24_valid(sourceDUT.crFile_io_mcr_write_24_valid),.mcr_write_24_bits(sourceDUT.crFile_io_mcr_write_24_bits),.mcr_write_25_ready(n_mcr_write_25_ready),.mcr_write_25_valid(sourceDUT.crFile_io_mcr_write_25_valid),.mcr_write_25_bits(sourceDUT.crFile_io_mcr_write_25_bits),.mcr_write_26_ready(n_mcr_write_26_ready),.mcr_write_26_valid(sourceDUT.crFile_io_mcr_write_26_valid),.mcr_write_26_bits(sourceDUT.crFile_io_mcr_write_26_bits),.mcr_write_27_ready(n_mcr_write_27_ready),.mcr_write_27_valid(sourceDUT.crFile_io_mcr_write_27_valid),.mcr_write_27_bits(sourceDUT.crFile_io_mcr_write_27_bits),.mcr_write_28_ready(n_mcr_write_28_ready),.mcr_write_28_valid(sourceDUT.crFile_io_mcr_write_28_valid),.mcr_write_28_bits(sourceDUT.crFile_io_mcr_write_28_bits),.mcr_write_29_ready(n_mcr_write_29_ready),.mcr_write_29_valid(sourceDUT.crFile_io_mcr_write_29_valid),.mcr_write_29_bits(sourceDUT.crFile_io_mcr_write_29_bits),.mcr_write_30_ready(n_mcr_write_30_ready),.mcr_write_30_valid(sourceDUT.crFile_io_mcr_write_30_valid),.mcr_write_30_bits(sourceDUT.crFile_io_mcr_write_30_bits),.mcr_write_31_ready(n_mcr_write_31_ready),.mcr_write_31_valid(sourceDUT.crFile_io_mcr_write_31_valid),.mcr_write_31_bits(sourceDUT.crFile_io_mcr_write_31_bits),.mcr_write_32_ready(n_mcr_write_32_ready),.mcr_write_32_valid(sourceDUT.crFile_io_mcr_write_32_valid),.mcr_write_32_bits(sourceDUT.crFile_io_mcr_write_32_bits),.mcr_write_33_ready(n_mcr_write_33_ready),.mcr_write_33_valid(sourceDUT.crFile_io_mcr_write_33_valid),.mcr_write_33_bits(sourceDUT.crFile_io_mcr_write_33_bits),.mcr_write_34_ready(n_mcr_write_34_ready),.mcr_write_34_valid(sourceDUT.crFile_io_mcr_write_34_valid),.mcr_write_34_bits(sourceDUT.crFile_io_mcr_write_34_bits),.mcr_write_35_ready(n_mcr_write_35_ready),.mcr_write_35_valid(sourceDUT.crFile_io_mcr_write_35_valid),.mcr_write_35_bits(sourceDUT.crFile_io_mcr_write_35_bits),.mcr_write_36_ready(n_mcr_write_36_ready),.mcr_write_36_valid(sourceDUT.crFile_io_mcr_write_36_valid),.mcr_write_36_bits(sourceDUT.crFile_io_mcr_write_36_bits),.mcr_write_37_ready(n_mcr_write_37_ready),.mcr_write_37_valid(sourceDUT.crFile_io_mcr_write_37_valid),.mcr_write_37_bits(sourceDUT.crFile_io_mcr_write_37_bits),.mcr_write_38_ready(n_mcr_write_38_ready),.mcr_write_38_valid(sourceDUT.crFile_io_mcr_write_38_valid),.mcr_write_38_bits(sourceDUT.crFile_io_mcr_write_38_bits),.mcr_write_39_ready(n_mcr_write_39_ready),.mcr_write_39_valid(sourceDUT.crFile_io_mcr_write_39_valid),.mcr_write_39_bits(sourceDUT.crFile_io_mcr_write_39_bits),.mcr_write_40_ready(n_mcr_write_40_ready),.mcr_write_40_valid(sourceDUT.crFile_io_mcr_write_40_valid),.mcr_write_40_bits(sourceDUT.crFile_io_mcr_write_40_bits),.mcr_write_41_ready(n_mcr_write_41_ready),.mcr_write_41_valid('0),.mcr_write_41_bits('0),.mcr_write_42_ready(n_mcr_write_42_ready),.mcr_write_42_valid('0),.mcr_write_42_bits('0),.mcr_write_43_ready(n_mcr_write_43_ready),.mcr_write_43_valid('0),.mcr_write_43_bits('0),.mcr_write_44_ready(n_mcr_write_44_ready),.mcr_write_44_valid('0),.mcr_write_44_bits('0),.mcr_write_45_ready(n_mcr_write_45_ready),.mcr_write_45_valid('0),.mcr_write_45_bits('0),.mcr_write_46_ready(n_mcr_write_46_ready),.mcr_write_46_valid('0),.mcr_write_46_bits('0),.mcr_write_47_ready(n_mcr_write_47_ready),.mcr_write_47_valid('0),.mcr_write_47_bits('0),.mcr_write_48_ready(n_mcr_write_48_ready),.mcr_write_48_valid('0),.mcr_write_48_bits('0),.mcr_write_49_ready(n_mcr_write_49_ready),.mcr_write_49_valid('0),.mcr_write_49_bits('0),.mcr_write_50_ready(n_mcr_write_50_ready),.mcr_write_50_valid('0),.mcr_write_50_bits('0),.mcr_write_51_ready(n_mcr_write_51_ready),.mcr_write_51_valid('0),.mcr_write_51_bits('0),.mcr_write_52_ready(n_mcr_write_52_ready),.mcr_write_52_valid('0),.mcr_write_52_bits('0),.mcr_write_53_ready(n_mcr_write_53_ready),.mcr_write_53_valid('0),.mcr_write_53_bits('0),.mcr_write_54_ready(n_mcr_write_54_ready),.mcr_write_54_valid('0),.mcr_write_54_bits('0),.mcr_write_55_ready(n_mcr_write_55_ready),.mcr_write_55_valid(sourceDUT.crFile_io_mcr_write_55_valid),.mcr_write_55_bits(sourceDUT.crFile_io_mcr_write_55_bits),.mcr_write_56_ready(n_mcr_write_56_ready),.mcr_write_56_valid('0),.mcr_write_56_bits('0),.mcr_write_57_ready(n_mcr_write_57_ready),.mcr_write_57_valid('0),.mcr_write_57_bits('0),.mcr_wstrb(io_ctrl_w_bits_strb));
wire sourceWrite = sourceDUT.crFile_io_mcr_write_16_valid | sourceDUT.crFile_io_mcr_write_17_valid | sourceDUT.crFile_io_mcr_write_18_valid | sourceDUT.crFile_io_mcr_write_19_valid | sourceDUT.crFile_io_mcr_write_20_valid | sourceDUT.crFile_io_mcr_write_21_valid | sourceDUT.crFile_io_mcr_write_22_valid | sourceDUT.crFile_io_mcr_write_23_valid | sourceDUT.crFile_io_mcr_write_24_valid | sourceDUT.crFile_io_mcr_write_25_valid | sourceDUT.crFile_io_mcr_write_26_valid | sourceDUT.crFile_io_mcr_write_27_valid | sourceDUT.crFile_io_mcr_write_28_valid | sourceDUT.crFile_io_mcr_write_29_valid | sourceDUT.crFile_io_mcr_write_30_valid | sourceDUT.crFile_io_mcr_write_31_valid | sourceDUT.crFile_io_mcr_write_32_valid | sourceDUT.crFile_io_mcr_write_33_valid | sourceDUT.crFile_io_mcr_write_34_valid | sourceDUT.crFile_io_mcr_write_35_valid | sourceDUT.crFile_io_mcr_write_36_valid | sourceDUT.crFile_io_mcr_write_37_valid | sourceDUT.crFile_io_mcr_write_38_valid | sourceDUT.crFile_io_mcr_write_39_valid | sourceDUT.crFile_io_mcr_write_40_valid | sourceDUT.crFile_io_mcr_write_55_valid;
task automatic tick(); #1;if(cycles>0)begin
if(n_mcr_read_0_bits!==expected[0])$fatal(1,"word 0 readback cycle=%0d",cycles);
if(!(n_mcr_read_0_valid && n_mcr_write_0_ready))$fatal(1,"word 0 handshake");
if(n_mcr_read_1_bits!==expected[1])$fatal(1,"word 1 readback cycle=%0d",cycles);
if(!(n_mcr_read_1_valid && n_mcr_write_1_ready))$fatal(1,"word 1 handshake");
if(n_mcr_read_2_bits!==expected[2])$fatal(1,"word 2 readback cycle=%0d",cycles);
if(!(n_mcr_read_2_valid && n_mcr_write_2_ready))$fatal(1,"word 2 handshake");
if(n_mcr_read_3_bits!==expected[3])$fatal(1,"word 3 readback cycle=%0d",cycles);
if(!(n_mcr_read_3_valid && n_mcr_write_3_ready))$fatal(1,"word 3 handshake");
if(n_mcr_read_4_bits!==expected[4])$fatal(1,"word 4 readback cycle=%0d",cycles);
if(!(n_mcr_read_4_valid && n_mcr_write_4_ready))$fatal(1,"word 4 handshake");
if(n_mcr_read_5_bits!==expected[5])$fatal(1,"word 5 readback cycle=%0d",cycles);
if(!(n_mcr_read_5_valid && n_mcr_write_5_ready))$fatal(1,"word 5 handshake");
if(n_mcr_read_6_bits!==expected[6])$fatal(1,"word 6 readback cycle=%0d",cycles);
if(!(n_mcr_read_6_valid && n_mcr_write_6_ready))$fatal(1,"word 6 handshake");
if(n_mcr_read_7_bits!==expected[7])$fatal(1,"word 7 readback cycle=%0d",cycles);
if(!(n_mcr_read_7_valid && n_mcr_write_7_ready))$fatal(1,"word 7 handshake");
if(n_mcr_read_8_bits!==expected[8])$fatal(1,"word 8 readback cycle=%0d",cycles);
if(!(n_mcr_read_8_valid && n_mcr_write_8_ready))$fatal(1,"word 8 handshake");
if(n_mcr_read_9_bits!==expected[9])$fatal(1,"word 9 readback cycle=%0d",cycles);
if(!(n_mcr_read_9_valid && n_mcr_write_9_ready))$fatal(1,"word 9 handshake");
if(n_mcr_read_10_bits!==expected[10])$fatal(1,"word 10 readback cycle=%0d",cycles);
if(!(n_mcr_read_10_valid && n_mcr_write_10_ready))$fatal(1,"word 10 handshake");
if(n_mcr_read_11_bits!==expected[11])$fatal(1,"word 11 readback cycle=%0d",cycles);
if(!(n_mcr_read_11_valid && n_mcr_write_11_ready))$fatal(1,"word 11 handshake");
if(n_mcr_read_12_bits!==expected[12])$fatal(1,"word 12 readback cycle=%0d",cycles);
if(!(n_mcr_read_12_valid && n_mcr_write_12_ready))$fatal(1,"word 12 handshake");
if(n_mcr_read_13_bits!==expected[13])$fatal(1,"word 13 readback cycle=%0d",cycles);
if(!(n_mcr_read_13_valid && n_mcr_write_13_ready))$fatal(1,"word 13 handshake");
if(n_mcr_read_14_bits!==expected[14])$fatal(1,"word 14 readback cycle=%0d",cycles);
if(!(n_mcr_read_14_valid && n_mcr_write_14_ready))$fatal(1,"word 14 handshake");
if(n_mcr_read_15_bits!==expected[15])$fatal(1,"word 15 readback cycle=%0d",cycles);
if(!(n_mcr_read_15_valid && n_mcr_write_15_ready))$fatal(1,"word 15 handshake");
if(n_mcr_read_16_bits!==expected[16])$fatal(1,"word 16 readback cycle=%0d",cycles);
if(!(n_mcr_read_16_valid && n_mcr_write_16_ready))$fatal(1,"word 16 handshake");
if(sourceDUT.dramTimings_tWTR!==expected[16])$fatal(1,"source word 16 differs");
if(n_timings_tWTR!==7'(expected[16]))$fatal(1,"word 16 truncation");
if(n_mcr_read_17_bits!==expected[17])$fatal(1,"word 17 readback cycle=%0d",cycles);
if(!(n_mcr_read_17_valid && n_mcr_write_17_ready))$fatal(1,"word 17 handshake");
if(sourceDUT.dramTimings_tWR!==expected[17])$fatal(1,"source word 17 differs");
if(n_timings_tWR!==7'(expected[17]))$fatal(1,"word 17 truncation");
if(n_mcr_read_18_bits!==expected[18])$fatal(1,"word 18 readback cycle=%0d",cycles);
if(!(n_mcr_read_18_valid && n_mcr_write_18_ready))$fatal(1,"word 18 handshake");
if(sourceDUT.dramTimings_tRTRS!==expected[18])$fatal(1,"source word 18 differs");
if(n_timings_tRTRS!==7'(expected[18]))$fatal(1,"word 18 truncation");
if(n_mcr_read_19_bits!==expected[19])$fatal(1,"word 19 readback cycle=%0d",cycles);
if(!(n_mcr_read_19_valid && n_mcr_write_19_ready))$fatal(1,"word 19 handshake");
if(sourceDUT.dramTimings_tRTP!==expected[19])$fatal(1,"source word 19 differs");
if(n_timings_tRTP!==7'(expected[19]))$fatal(1,"word 19 truncation");
if(n_mcr_read_20_bits!==expected[20])$fatal(1,"word 20 readback cycle=%0d",cycles);
if(!(n_mcr_read_20_valid && n_mcr_write_20_ready))$fatal(1,"word 20 handshake");
if(sourceDUT.dramTimings_tRP!==expected[20])$fatal(1,"source word 20 differs");
if(n_timings_tRP!==7'(expected[20]))$fatal(1,"word 20 truncation");
if(n_mcr_read_21_bits!==expected[21])$fatal(1,"word 21 readback cycle=%0d",cycles);
if(!(n_mcr_read_21_valid && n_mcr_write_21_ready))$fatal(1,"word 21 handshake");
if(sourceDUT.dramTimings_tRRD!==expected[21])$fatal(1,"source word 21 differs");
if(n_timings_tRRD!==7'(expected[21]))$fatal(1,"word 21 truncation");
if(n_mcr_read_22_bits!==expected[22])$fatal(1,"word 22 readback cycle=%0d",cycles);
if(!(n_mcr_read_22_valid && n_mcr_write_22_ready))$fatal(1,"word 22 handshake");
if(sourceDUT.dramTimings_tRFC!==expected[22])$fatal(1,"source word 22 differs");
if(n_timings_tRFC!==10'(expected[22]))$fatal(1,"word 22 truncation");
if(n_mcr_read_23_bits!==expected[23])$fatal(1,"word 23 readback cycle=%0d",cycles);
if(!(n_mcr_read_23_valid && n_mcr_write_23_ready))$fatal(1,"word 23 handshake");
if(sourceDUT.dramTimings_tRCD!==expected[23])$fatal(1,"source word 23 differs");
if(n_timings_tRCD!==7'(expected[23]))$fatal(1,"word 23 truncation");
if(n_mcr_read_24_bits!==expected[24])$fatal(1,"word 24 readback cycle=%0d",cycles);
if(!(n_mcr_read_24_valid && n_mcr_write_24_ready))$fatal(1,"word 24 handshake");
if(sourceDUT.dramTimings_tRC!==expected[24])$fatal(1,"source word 24 differs");
if(n_timings_tRC!==7'(expected[24]))$fatal(1,"word 24 truncation");
if(n_mcr_read_25_bits!==expected[25])$fatal(1,"word 25 readback cycle=%0d",cycles);
if(!(n_mcr_read_25_valid && n_mcr_write_25_ready))$fatal(1,"word 25 handshake");
if(sourceDUT.dramTimings_tREFI!==expected[25])$fatal(1,"source word 25 differs");
if(n_timings_tREFI!==14'(expected[25]))$fatal(1,"word 25 truncation");
if(n_mcr_read_26_bits!==expected[26])$fatal(1,"word 26 readback cycle=%0d",cycles);
if(!(n_mcr_read_26_valid && n_mcr_write_26_ready))$fatal(1,"word 26 handshake");
if(sourceDUT.dramTimings_tRAS!==expected[26])$fatal(1,"source word 26 differs");
if(n_timings_tRAS!==7'(expected[26]))$fatal(1,"word 26 truncation");
if(n_mcr_read_27_bits!==expected[27])$fatal(1,"word 27 readback cycle=%0d",cycles);
if(!(n_mcr_read_27_valid && n_mcr_write_27_ready))$fatal(1,"word 27 handshake");
if(sourceDUT.dramTimings_tFAW!==expected[27])$fatal(1,"source word 27 differs");
if(n_timings_tFAW!==7'(expected[27]))$fatal(1,"word 27 truncation");
if(n_mcr_read_28_bits!==expected[28])$fatal(1,"word 28 readback cycle=%0d",cycles);
if(!(n_mcr_read_28_valid && n_mcr_write_28_ready))$fatal(1,"word 28 handshake");
if(sourceDUT.dramTimings_tCCD!==expected[28])$fatal(1,"source word 28 differs");
if(n_timings_tCCD!==7'(expected[28]))$fatal(1,"word 28 truncation");
if(n_mcr_read_29_bits!==expected[29])$fatal(1,"word 29 readback cycle=%0d",cycles);
if(!(n_mcr_read_29_valid && n_mcr_write_29_ready))$fatal(1,"word 29 handshake");
if(sourceDUT.dramTimings_tCWD!==expected[29])$fatal(1,"source word 29 differs");
if(n_timings_tCWD!==7'(expected[29]))$fatal(1,"word 29 truncation");
if(n_mcr_read_30_bits!==expected[30])$fatal(1,"word 30 readback cycle=%0d",cycles);
if(!(n_mcr_read_30_valid && n_mcr_write_30_ready))$fatal(1,"word 30 handshake");
if(sourceDUT.dramTimings_tCMD!==expected[30])$fatal(1,"source word 30 differs");
if(n_timings_tCMD!==7'(expected[30]))$fatal(1,"word 30 truncation");
if(n_mcr_read_31_bits!==expected[31])$fatal(1,"word 31 readback cycle=%0d",cycles);
if(!(n_mcr_read_31_valid && n_mcr_write_31_ready))$fatal(1,"word 31 handshake");
if(sourceDUT.dramTimings_tCAS!==expected[31])$fatal(1,"source word 31 differs");
if(n_timings_tCAS!==7'(expected[31]))$fatal(1,"word 31 truncation");
if(n_mcr_read_32_bits!==expected[32])$fatal(1,"word 32 readback cycle=%0d",cycles);
if(!(n_mcr_read_32_valid && n_mcr_write_32_ready))$fatal(1,"word 32 handshake");
if(sourceDUT.dramTimings_tAL!==expected[32])$fatal(1,"source word 32 differs");
if(n_timings_tAL!==7'(expected[32]))$fatal(1,"word 32 truncation");
if(n_mcr_read_33_bits!==expected[33])$fatal(1,"word 33 readback cycle=%0d",cycles);
if(!(n_mcr_read_33_valid && n_mcr_write_33_ready))$fatal(1,"word 33 handshake");
if(sourceDUT.backendLatency!==expected[33])$fatal(1,"source word 33 differs");
if(n_backendLatency!==12'(expected[33]))$fatal(1,"word 33 truncation");
if(n_mcr_read_34_bits!==expected[34])$fatal(1,"word 34 readback cycle=%0d",cycles);
if(!(n_mcr_read_34_valid && n_mcr_write_34_ready))$fatal(1,"word 34 handshake");
if(sourceDUT.openPagePolicy!==expected[34])$fatal(1,"source word 34 differs");
if(n_openPagePolicy!==1'(expected[34]))$fatal(1,"word 34 truncation");
if(n_mcr_read_35_bits!==expected[35])$fatal(1,"word 35 readback cycle=%0d",cycles);
if(!(n_mcr_read_35_valid && n_mcr_write_35_ready))$fatal(1,"word 35 handshake");
if(sourceDUT.rowAddr_mask!==expected[35])$fatal(1,"source word 35 differs");
if(n_rowAddrMask!==25'(expected[35]))$fatal(1,"word 35 truncation");
if(n_mcr_read_36_bits!==expected[36])$fatal(1,"word 36 readback cycle=%0d",cycles);
if(!(n_mcr_read_36_valid && n_mcr_write_36_ready))$fatal(1,"word 36 handshake");
if(sourceDUT.rowAddr_offset!==expected[36])$fatal(1,"source word 36 differs");
if(n_rowAddrOffset!==32'(expected[36]))$fatal(1,"word 36 truncation");
if(n_mcr_read_37_bits!==expected[37])$fatal(1,"word 37 readback cycle=%0d",cycles);
if(!(n_mcr_read_37_valid && n_mcr_write_37_ready))$fatal(1,"word 37 handshake");
if(sourceDUT.rankAddr_mask!==expected[37])$fatal(1,"source word 37 differs");
if(n_rankAddrMask!==2'(expected[37]))$fatal(1,"word 37 truncation");
if(n_mcr_read_38_bits!==expected[38])$fatal(1,"word 38 readback cycle=%0d",cycles);
if(!(n_mcr_read_38_valid && n_mcr_write_38_ready))$fatal(1,"word 38 handshake");
if(sourceDUT.rankAddr_offset!==expected[38])$fatal(1,"source word 38 differs");
if(n_rankAddrOffset!==32'(expected[38]))$fatal(1,"word 38 truncation");
if(n_mcr_read_39_bits!==expected[39])$fatal(1,"word 39 readback cycle=%0d",cycles);
if(!(n_mcr_read_39_valid && n_mcr_write_39_ready))$fatal(1,"word 39 handshake");
if(sourceDUT.bankAddr_mask!==expected[39])$fatal(1,"source word 39 differs");
if(n_bankAddrMask!==3'(expected[39]))$fatal(1,"word 39 truncation");
if(n_mcr_read_40_bits!==expected[40])$fatal(1,"word 40 readback cycle=%0d",cycles);
if(!(n_mcr_read_40_valid && n_mcr_write_40_ready))$fatal(1,"word 40 handshake");
if(sourceDUT.bankAddr_offset!==expected[40])$fatal(1,"source word 40 differs");
if(n_bankAddrOffset!==32'(expected[40]))$fatal(1,"word 40 truncation");
if(n_mcr_read_41_bits!==expected[41])$fatal(1,"word 41 readback cycle=%0d",cycles);
if(!(n_mcr_read_41_valid && n_mcr_write_41_ready))$fatal(1,"word 41 handshake");
if(n_mcr_read_42_bits!==expected[42])$fatal(1,"word 42 readback cycle=%0d",cycles);
if(!(n_mcr_read_42_valid && n_mcr_write_42_ready))$fatal(1,"word 42 handshake");
if(n_mcr_read_43_bits!==expected[43])$fatal(1,"word 43 readback cycle=%0d",cycles);
if(!(n_mcr_read_43_valid && n_mcr_write_43_ready))$fatal(1,"word 43 handshake");
if(n_mcr_read_44_bits!==expected[44])$fatal(1,"word 44 readback cycle=%0d",cycles);
if(!(n_mcr_read_44_valid && n_mcr_write_44_ready))$fatal(1,"word 44 handshake");
if(n_mcr_read_45_bits!==expected[45])$fatal(1,"word 45 readback cycle=%0d",cycles);
if(!(n_mcr_read_45_valid && n_mcr_write_45_ready))$fatal(1,"word 45 handshake");
if(n_mcr_read_46_bits!==expected[46])$fatal(1,"word 46 readback cycle=%0d",cycles);
if(!(n_mcr_read_46_valid && n_mcr_write_46_ready))$fatal(1,"word 46 handshake");
if(n_mcr_read_47_bits!==expected[47])$fatal(1,"word 47 readback cycle=%0d",cycles);
if(!(n_mcr_read_47_valid && n_mcr_write_47_ready))$fatal(1,"word 47 handshake");
if(n_mcr_read_48_bits!==expected[48])$fatal(1,"word 48 readback cycle=%0d",cycles);
if(!(n_mcr_read_48_valid && n_mcr_write_48_ready))$fatal(1,"word 48 handshake");
if(n_mcr_read_49_bits!==expected[49])$fatal(1,"word 49 readback cycle=%0d",cycles);
if(!(n_mcr_read_49_valid && n_mcr_write_49_ready))$fatal(1,"word 49 handshake");
if(n_mcr_read_50_bits!==expected[50])$fatal(1,"word 50 readback cycle=%0d",cycles);
if(!(n_mcr_read_50_valid && n_mcr_write_50_ready))$fatal(1,"word 50 handshake");
if(n_mcr_read_51_bits!==expected[51])$fatal(1,"word 51 readback cycle=%0d",cycles);
if(!(n_mcr_read_51_valid && n_mcr_write_51_ready))$fatal(1,"word 51 handshake");
if(n_mcr_read_52_bits!==expected[52])$fatal(1,"word 52 readback cycle=%0d",cycles);
if(!(n_mcr_read_52_valid && n_mcr_write_52_ready))$fatal(1,"word 52 handshake");
if(n_mcr_read_53_bits!==expected[53])$fatal(1,"word 53 readback cycle=%0d",cycles);
if(!(n_mcr_read_53_valid && n_mcr_write_53_ready))$fatal(1,"word 53 handshake");
if(n_mcr_read_54_bits!==expected[54])$fatal(1,"word 54 readback cycle=%0d",cycles);
if(!(n_mcr_read_54_valid && n_mcr_write_54_ready))$fatal(1,"word 54 handshake");
if(n_mcr_read_55_bits!==expected[55])$fatal(1,"word 55 readback cycle=%0d",cycles);
if(!(n_mcr_read_55_valid && n_mcr_write_55_ready))$fatal(1,"word 55 handshake");
if(sourceDUT.relaxFunctionalModel!==expected[55])$fatal(1,"source word 55 differs");
if(n_relaxFunctionalModel!==1'(expected[55]))$fatal(1,"word 55 truncation");
if(n_mcr_read_56_bits!==expected[56])$fatal(1,"word 56 readback cycle=%0d",cycles);
if(!(n_mcr_read_56_valid && n_mcr_write_56_ready))$fatal(1,"word 56 handshake");
if(n_mcr_read_57_bits!==expected[57])$fatal(1,"word 57 readback cycle=%0d",cycles);
if(!(n_mcr_read_57_valid && n_mcr_write_57_ready))$fatal(1,"word 57 handshake");
end
if(sourceDUT.crFile_io_mcr_write_16_valid)begin
 expected[16]=sourceDUT.crFile_io_mcr_write_16_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_17_valid)begin
 expected[17]=sourceDUT.crFile_io_mcr_write_17_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_18_valid)begin
 expected[18]=sourceDUT.crFile_io_mcr_write_18_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_19_valid)begin
 expected[19]=sourceDUT.crFile_io_mcr_write_19_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_20_valid)begin
 expected[20]=sourceDUT.crFile_io_mcr_write_20_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_21_valid)begin
 expected[21]=sourceDUT.crFile_io_mcr_write_21_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_22_valid)begin
 expected[22]=sourceDUT.crFile_io_mcr_write_22_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_23_valid)begin
 expected[23]=sourceDUT.crFile_io_mcr_write_23_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_24_valid)begin
 expected[24]=sourceDUT.crFile_io_mcr_write_24_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_25_valid)begin
 expected[25]=sourceDUT.crFile_io_mcr_write_25_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_26_valid)begin
 expected[26]=sourceDUT.crFile_io_mcr_write_26_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_27_valid)begin
 expected[27]=sourceDUT.crFile_io_mcr_write_27_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_28_valid)begin
 expected[28]=sourceDUT.crFile_io_mcr_write_28_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_29_valid)begin
 expected[29]=sourceDUT.crFile_io_mcr_write_29_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_30_valid)begin
 expected[30]=sourceDUT.crFile_io_mcr_write_30_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_31_valid)begin
 expected[31]=sourceDUT.crFile_io_mcr_write_31_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_32_valid)begin
 expected[32]=sourceDUT.crFile_io_mcr_write_32_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_33_valid)begin
 expected[33]=sourceDUT.crFile_io_mcr_write_33_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_34_valid)begin
 expected[34]=sourceDUT.crFile_io_mcr_write_34_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_35_valid)begin
 expected[35]=sourceDUT.crFile_io_mcr_write_35_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_36_valid)begin
 expected[36]=sourceDUT.crFile_io_mcr_write_36_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_37_valid)begin
 expected[37]=sourceDUT.crFile_io_mcr_write_37_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_38_valid)begin
 expected[38]=sourceDUT.crFile_io_mcr_write_38_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_39_valid)begin
 expected[39]=sourceDUT.crFile_io_mcr_write_39_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_40_valid)begin
 expected[40]=sourceDUT.crFile_io_mcr_write_40_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(sourceDUT.crFile_io_mcr_write_55_valid)begin
 expected[55]=sourceDUT.crFile_io_mcr_write_55_bits;writes++;
 zero_strobe_writes+=io_ctrl_w_bits_strb==0;reset_writes+=reset;
end
if(reset)begin
expected[0]=32'd0;
expected[1]=32'd0;
expected[2]=32'd0;
expected[3]=32'd0;
expected[4]=32'd0;
expected[5]=32'd0;
expected[6]=32'd0;
expected[7]=32'd0;
expected[8]=32'd0;
expected[9]=32'd0;
expected[10]=32'd0;
expected[11]=32'd0;
expected[12]=32'd0;
expected[13]=32'd0;
expected[14]=32'd0;
expected[15]=32'd0;
expected[16]=32'd8;
expected[17]=32'd15;
expected[18]=32'd2;
expected[19]=32'd8;
expected[20]=32'd14;
expected[21]=32'd8;
expected[22]=32'd160;
expected[23]=32'd14;
expected[24]=32'd47;
expected[25]=32'd7800;
expected[26]=32'd33;
expected[27]=32'd25;
expected[28]=32'd4;
expected[29]=32'd10;
expected[30]=32'd1;
expected[31]=32'd14;
expected[32]=32'd0;
expected[33]=32'd2;
expected[34]=32'd1;
expected[35]=32'd32767;
expected[36]=32'd18;
expected[37]=32'd3;
expected[38]=32'd16;
expected[39]=32'd7;
expected[40]=32'd13;
expected[41]=32'd0;
expected[42]=32'd0;
expected[43]=32'd0;
expected[44]=32'd0;
expected[45]=32'd0;
expected[46]=32'd0;
expected[47]=32'd0;
expected[48]=32'd0;
expected[49]=32'd0;
expected[50]=32'd0;
expected[51]=32'd0;
expected[52]=32'd0;
expected[53]=32'd0;
expected[54]=32'd0;
expected[55]=32'd0;
expected[56]=32'd0;
expected[57]=32'd0;
end
#1;clock=1;#1;clock=0;#1;cycles++;endtask

task automatic writeword(input int word,input logic[31:0] value,input bit reset_during_write);
 bit aw=0,wd=0,b=0,ca,cw,cb;int limit=0;
 io_ctrl_aw_bits_addr=word*4;io_ctrl_w_bits_data=value;io_ctrl_w_bits_strb=rnd()&15;
 while(!b)begin
  limit=limit+1;if(limit>256)$fatal(1,"MMIO write deadlock");
  io_ctrl_aw_valid=!aw&&(rnd()%4!=0);io_ctrl_w_valid=!wd&&(rnd()%4!=0);
  io_ctrl_b_ready=rnd()%4!=0;
  #1;
  if(reset_during_write && sourceWrite)begin
   reset=1;tick();reset=0;io_ctrl_aw_valid=0;io_ctrl_w_valid=0;tick();return;
  end
  ca=io_ctrl_aw_valid&&io_ctrl_aw_ready;cw=io_ctrl_w_valid&&io_ctrl_w_ready;
  cb=io_ctrl_b_valid&&io_ctrl_b_ready;tick();aw|=ca;wd|=cw;b|=cb;
 end
 io_ctrl_aw_valid=0;io_ctrl_w_valid=0;
endtask
task automatic readword(input int word);
 bit ar=0,done=0,ca,cr;int limit=0;
 io_ctrl_ar_bits_addr=word*4;
 while(!done)begin
  limit=limit+1;if(limit>256)$fatal(1,"MMIO read deadlock");
  io_ctrl_ar_valid=!ar&&(rnd()%4!=0);io_ctrl_r_ready=rnd()%4!=0;
  #1;ca=io_ctrl_ar_valid&&io_ctrl_ar_ready;cr=io_ctrl_r_valid&&io_ctrl_r_ready;
  if(cr)begin
   if(io_ctrl_r_bits_data!==expected[word])$fatal(1,"MMIO address/readback word=%0d",word);
   reads++;
  end
  tick();ar|=ca;done|=cr;
 end
 io_ctrl_ar_valid=0;
endtask
initial begin
 io_ctrl_w_bits_last=1;io_ctrl_b_ready=1;io_ctrl_r_ready=1;
 tick();tick();reset=0;

for(int i=0;i<58;i++)readword(i);
for(int round=0;round<20;round++)begin
for(int i=0;i<58;i++)if(58'h8001ffffff0000 & (58'd1<<i))begin
writeword(i,rnd(),round%13==0);readword(i);end
for(int i=0;i<58;i++)readword(i);
if(round%7==0)begin reset=1;tick();reset=0;tick();end
end
tick();
if(writes<590 || zero_strobe_writes<20 || reset_writes<30 || reads<1900)$fatal(1,"missing coverage");
$display("{\"cycles\":%0d,\"writes\":%0d,\"zero_strobe_writes\":%0d,\"reset_writes\":%0d,\"reads\":%0d}",
cycles,writes,zero_strobe_writes,reset_writes,reads);
$finish;end
endmodule