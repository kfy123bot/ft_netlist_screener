proc proc_chk_clock_si_effect {file_name threshold} {

  set file_o [open $file_name w]

  ##### 

  foreach_in_collection ck [all_clocks] {
    set ck_name [get_attr $ck full_name]
    foreach_in_collection net [get_clock_network_objects -type net -include_clock_gating_network $ck] {
      set max_delta [get_attr $net annotated_delay_delta_max ]
      set min_delta [get_attr $net annotated_delay_delta_min]

      if { (($max_delta!= "" ) && ($max_delta >= $threshold)) ||
           (($min_delta!= "" ) && ([expr abs($min_delta)] >= $threshold)) } {
        set net_name [get_attr $net full_name ]
        puts $file_o "$max_delta $min_delta $net_name $ck_name"
      }
    }
  }
  close $file_o
}

