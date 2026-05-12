proc proc_chk_b2b {file_name} {

  global array B2B_LEVEL
  global array B2B_END_CELL
  global array TRACED_CELL
  global array IS_CK_CELL
  array unset B2B_LEVEL
  array unset B2B_END_CELL
  array unset TRACED_CELL
  array unset IS_CK_CELL

  set file_o [open $file_name w]

  ############################
  #### find all ck buffer ####
  ############################
  set all_clock_buf [get_cell [get_clock_network_objects -type cell -include_clock_gating_network] -filter "number_of_pins==2"]
  foreach_in_collection cell $all_clock_buf {
    set cell_name [get_attr $cell full_name]
    set IS_CK_CELL($cell_name) 1
  }

  #################################################################
  ### find b2b end cells (load_cnt!=1 , and load_cell != CK_bUF)
  #################################################################
  foreach_in_collection cell $all_clock_buf {
    set cell_name [get_attr $cell full_name]
    if { ![info exists TRACED_CELL($cell_name)] } {
      set load_i_pin [get_pins -quiet -leaf -of_objects [get_nets -top -quiet -of_objects [get_pins -of_objects $cell -filter "direction==out"] ] -filter "direction==in" ]
      set load_cnt [sizeof_collection $load_i_pin]
      if { $load_cnt == 1 } {
        foreach_in_collection pin $load_i_pin {
          set load_cell_name [get_attr [get_cell -of_objects $pin -quiet] full_name]
          if {![info exists IS_CK_CELL($load_cell_name)]} {
            proc_trace_drive $cell_name 1 $cell_name
          }
        }
      } else {
            proc_trace_drive $cell_name 1 $cell_name
      }
    }
  }

  ########################
  ### generate report ####
  ########################
  proc_generate_b2b_report $file_o

  close $file_o

}

proc proc_generate_b2b_report {file_o} {
  global array B2B_LEVEL
  global array B2B_END_CELL

  array unset SUM_DATA
  set SUM_DATA(100) 0
  set SUM_DATA(50) 0
  set SUM_DATA(10) 0
  set SUM_DATA(3) 0
  set SUM_DATA(2) 0


  ################################
  ###### print b2b level report
  ################################
  set arr_list [list]
  foreach {key value} [array get B2B_LEVEL] {
    lappend arr_list [list $key $value]
  }
  set new_list [lsort -integer -decreasing -index 1 $arr_list]
  for {set i 0} {$i < [llength $new_list]} {incr i } {
     set name [lindex [ lindex $new_list $i] 0]
     set ck [get_attr [get_pin -of_objects  $name -filter "direction==out"] clocks -quiet]
     set ck_list ""
     foreach_in_collection clk $ck {
        set ck_name [get_attr $clk full_name]
        lappend ck_list "$ck_name"
     }
     puts $file_o "$B2B_LEVEL($name) : $name -> $B2B_END_CELL($name) : $ck_list"

     if {$B2B_LEVEL($name) >= 100 } { set SUM_DATA(100) [expr $SUM_DATA(100) + $B2B_LEVEL($name)]
     } elseif {$B2B_LEVEL($name) >= 50 } { set SUM_DATA(50) [expr $SUM_DATA(50) + $B2B_LEVEL($name)]
     } elseif {$B2B_LEVEL($name) >= 10 } { set SUM_DATA(10) [expr $SUM_DATA(10) + $B2B_LEVEL($name)]
     } elseif {$B2B_LEVEL($name) >= 3 } { set SUM_DATA(3) [expr $SUM_DATA(3) + $B2B_LEVEL($name)]
     } else { set SUM_DATA(2) [expr $SUM_DATA(2) + $B2B_LEVEL($name)] }

  }

  ###############################
  #### print statistics report ##
  ###############################
  set all_buf_cnt [sizeof_collection [get_cell [get_clock_network_objects -type cell -include_clock_gating_network] -filter "number_of_pins==2"] ]
  set all_icg_cnt [sizeof_collection [get_cell [get_clock_network_objects -type cell -include_clock_gating_network ] -filter "is_integrated_clock_gating_cell==true" ] ]
  set all_seq_cnt [sizeof_collection [get_cell [get_clock_network_objects -type register -include_clock_gating_network ] -filter "is_integrated_clock_gating_cell==false" ] ]
  puts $file_o ""
  puts $file_o "total register count           : $all_seq_cnt"
  puts $file_o "total ICG count                : $all_icg_cnt"
  puts $file_o "total clock buffer count       : $all_buf_cnt"
  puts $file_o "       b2b level >= 100        : $SUM_DATA(100)"
  puts $file_o " 100 > b2b level >= 50         : $SUM_DATA(50)"
  puts $file_o "  50 > b2b level >= 10         : $SUM_DATA(10)"
  puts $file_o "  10 > b2b level >= 3          : $SUM_DATA(3)"
  puts $file_o "   3 > b2b level >= 2          : $SUM_DATA(2)"

}

proc proc_trace_drive {cell_name level end_cell} {

  global array B2B_LEVEL
  global array B2B_END_CELL
  global array TRACED_CELL
  global array IS_CK_CELL

  set TRACED_CELL($cell_name) 1

  set drive_net [get_nets -top -quiet -of_objects [get_pins -of_objects $cell_name -filter "direction==in"] ]
  set drive_net_load_cnt [get_attr $drive_net number_of_leaf_loads ]
  set drive_pin [get_pins -quiet -leaf -of_objects $drive_net -filter "direction==out" ]
  set drive_cell_name [get_attr [get_cell -of_objects $drive_pin -quiet] full_name]

  ## check if it is final start point
  if { ($drive_net_load_cnt != 1) || ![info exists IS_CK_CELL($drive_cell_name)] } {
    if { $level != 1 } {
      set B2B_LEVEL($cell_name) $level
      set B2B_END_CELL($cell_name) $end_cell
    }
  } else {
    if { [info exists TRACED_CELL($drive_cell_name) ] } { echo "Error: trace twice $drive_cell_name" }
    incr level
    proc_trace_drive $drive_cell_name $level $end_cell
  }

}

