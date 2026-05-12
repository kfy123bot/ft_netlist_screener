proc proc_chk_unclock_leaf {file_name} {

  set file_o [open $file_name w]

  ##### search E/TE tie value
  set all_seq [get_cell -hier * -filter "is_sequential==true"]
  foreach_in_collection seq $all_seq {
    set cell_name [get_attr $seq full_name]
    set lib_cell [get_attr $seq lib_cell ]
    foreach_in_collection lib $lib_cell {
      set lib_ck_pin_list [get_lib_pins -of_objects $lib -quiet -filter "clock==true && direction==in"]
      foreach_in_collection ck_pin $lib_ck_pin_list {
        set ck_pin_name [get_attr $ck_pin full_name]
        set pin_name [ regsub {.*/} $ck_pin_name "" ]
        set cell_ck_pin [get_pins -of_objects $seq -filter "direction==in && lib_pin_name==$pin_name" -quiet]
        set has_clocks [get_attr $cell_ck_pin clocks -quiet]
        if {  ($has_clocks == "") } {
          puts $file_o "$cell_name $pin_name"
        }
      }
    }
  }

  close $file_o
}

