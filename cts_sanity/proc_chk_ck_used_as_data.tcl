proc proc_chk_ck_used_as_data {file_name} {

  set file_o [open $file_name w]

  set all_seq [get_cell -hier * -filter "is_sequential==true" ]
  foreach_in_collection seq $all_seq {
    set all_d_pin [get_pins -of_objects $seq -quiet -filter "direction==in && is_clock_pin==false && is_clock_used_as_data==true"]
    foreach_in_collection dpin $all_d_pin {
      set dpin_name [get_attr $dpin full_name]
      set cklist [get_attr $dpin clocks -quiet]
      set total_ck ""
      foreach_in_collection ck $cklist {
        set ck_name [get_attr $ck full_name]
        append total_ck "$ck_name "
      }
      puts $file_o "$dpin_name : $total_ck"
    }

  }

  close $file_o

}

