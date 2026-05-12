####################################
######  CTS sanity main flow  ######
####################################
## scripts paths
source  ../scripts/cts_sanity/cts_sanity_procs.tcl

## report paths
set CTS_RPTS ./cts_rpts

file mkdir $CTS_RPTS

####################################
# 1. Basic QA
####################################

### check icg tie constant
echo "CV_INFO: check ICG EN/TE tie constant"
proc_chk_icg_tie_value ${CTS_RPTS}/chk_icg_tie_value.rpt

### cell input pins no tiecell
echo "CV_INFO: check cell input pins no tiecell"
proc_chk_inpin_no_tiecell ${CTS_RPTS}/chk_inpin_no_tiecell.rpt

### check clock no leaf
echo "CV_INFO: check clock no load"
proc_chk_clock_no_load ${CTS_RPTS}/chk_clock_no_load.rpt

### icg no load
echo "CV_INFO: check ICG no load"
proc_chk_icg_no_load ${CTS_RPTS}/chk_icg_no_load.rpt

### DFF.D has clock propagate
echo "CV_INFO: check DFF.D has clock propagate"
proc_chk_ck_used_as_data ${CTS_RPTS}/chk_ck_used_as_data.rpt

### check dff no gated
#echo "CV_INFO: check dff no gated"
#proc_chk_seq_no_gated ${CTS_RPTS}/chk_seq_no_gated.rpt

### input floating check
echo "CV_INFO: check input floating"
proc_chk_input_float ${CTS_RPTS}/chk_input_float.rpt

### input nets with multiple drivers
echo "CV_INFO: check nets with multiple drivers"
proc_chk_nets_with_multiple_drivers ${CTS_RPTS}/chk_nets_multiple_drivers.rpt

### dont use cell check 
echo "CV_INFO: check dont use cell"
proc_chk_dont_use_cell ${CTS_RPTS}/chk_dont_use_cell.rpt

### basic clock info report
#echo "CV_INFO: print basic clock infor"
#proc_chk_basic_qa ${CTS_RPTS}/chk_basic_qa.csv 1

### check unclock leaf pin
echo "CV_INFO: check dff no clock propagate"
proc_chk_unclock_leaf ${CTS_RPTS}/chk_unclock_leaf.rpt

### CK type
echo "CV_INFO: check clock path cell type"
proc_chk_ck_type ${CTS_RPTS}/chk_ck_type.rpt ${CTS_RPTS}/eco_chk_ck_type.tcl

####################################
# 2. Clock Structure
####################################

### print clock structure
### clock re-convergence
### level difference
#echo "CV_INFO: print clock structure"
#echo "CV_INFO: check clock re-convergence"
#echo "CV_INFO: check clock level difference"
##proc_list_ck_struc ${CTS_RPTS}/cts_no_flatten 0 0
##proc_list_ck_struc ${CTS_RPTS}/cts_flatten 1 0
#
#
#### list clock relationship
#echo "CV_INFO: print master/generate clock relationship"
#proc_list_master_gen_clk ${CTS_RPTS}/list_master_gen_clk.rpt
#
#### check clock group error
#echo "CV_INFO: check clock group setting"
#proc_chk_ck_group ${CTS_RPTS}/chk_ck_group.rpt
#
#### check master & genclk been set as async path
#echo "CV_INFO: check master/genclk been set as async path"
#proc_chk_master_genclk_async_path ${CTS_RPTS}/chk_master_genclk_async_path.rpt
#
#
#### check b2b (long single buffer chain ) 
#echo "CV_INFO: check b2b buffer chain"
#proc_chk_b2b ${CTS_RPTS}/chk_b2b.rpt
#
#### Clock si effect 
#echo "CV_INFO: check clock si"
#proc_chk_clock_si_effect ${CTS_RPTS}/chk_clock_si_effect.rpt 0.001


