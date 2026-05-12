proc proc_chk_subsys_multi_clk_in {file_name subsys_list} {

  global array FIND_CLK_IN_SUBSYS
  global array TRACE_CLK_FOR_PIN
  array unset FIND_CLK_IN_SUBSYS
  array unset TRACE_CLK_FOR_PIN

  set file_o [open $file_name w]

  ##### 
  for {set i 0 } { $i < [llength $subsys_list]} { incr i } {
    array unset FIND_CLK_IN_SUBSYS
    set subsys_name [lindex $subsys_list $i]
#    echo " $subsys_name"
    set i_pin [get_pins -of_objects [get_cell $subsys_name -quiet] -quiet -filter "direction==in"]
    foreach_in_collection ipin $i_pin {
      set drive_net_is_clock [get_attr [get_net -top -of_objects $ipin -quiet] is_clock_network]
      if {$drive_net_is_clock == true } {
        array unset TRACE_CLK_FOR_PIN
        set pin_name [get_attr $ipin full_name]
        set drive_net_clock [get_attr [get_pins -leaf -of_objects [get_net -top -of_objects $ipin -quiet] -quiet -filter "direction==out"] clocks]
        foreach_in_collection ck $drive_net_clock {
          proc_set_clk_attr $ck $pin_name $file_o
#          puts $file_o "$subsys_name $pin_name"        
        }
      }
    }
  }

  close $file_o
  array unset FIND_CLK_IN_SUBSYS
  array unset TRACE_CLK_FOR_PIN

}

proc proc_set_clk_attr { clk pin_name file_o } {
  global array FIND_CLK_IN_SUBSYS
  global array TRACE_CLK_FOR_PIN

  set ck_name [get_attr $clk full_name]
  if { ![info exists TRACE_CLK_FOR_PIN($ck_name)] } {
    set TRACE_CLK_FOR_PIN($ck_name) 1
#    echo "$ck_name $pin_name"
    if { [info exists FIND_CLK_IN_SUBSYS($ck_name)] } {
      set old_pin_name [regsub -all {\[} [regsub -all {\]} $FIND_CLK_IN_SUBSYS($ck_name) "_RIGHT_BRACKET_"] "_LEFT_BRACKET_"]
      set new_pin_name [regsub -all {\[} [regsub -all {\]} $pin_name "_RIGHT_BRACKET_"] "_LEFT_BRACKET_"]
      if { ![string match $old_pin_name $new_pin_name]} {
#        echo "error: $ck_name $pin_name"
        puts $file_o "$ck_name $FIND_CLK_IN_SUBSYS($ck_name) $pin_name"
      }
    } else {
      set FIND_CLK_IN_SUBSYS($ck_name) $pin_name
    }

    set m_clk [get_attr $clk master_clock -quiet]
    if {$m_clk != ""} {
      proc_set_clk_attr $m_clk $pin_name $file_o
    }
  }

}

