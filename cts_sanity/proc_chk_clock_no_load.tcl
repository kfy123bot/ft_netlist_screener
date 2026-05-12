proc proc_chk_clock_no_load {file_name} {

  set file_o [open $file_name w]

  ##### 
  foreach_in_collection ck [all_clocks] {
    set ck_name [get_attr $ck full_name]
    set all_reg [get_clock_network_objects -type register -include_clock_gating_network $ck]
    if {$all_reg == ""} {
      puts $file_o "$ck_name"
    }
  }

  close $file_o
}

