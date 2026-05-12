proc proc_chk_seq_no_gated {file_name} {

  set file_o [open $file_name w]

  ##### 
  ##### check no gated DFF
  #####
  set all_seq  [get_cell -hier * -filter "is_integrated_clock_gating_cell==false && is_black_box==false && is_sequential==true"]
  set total_seq [sizeof_collection $all_seq]
  set no_gated_dff 0
  set no_gated_dff_list ""
  foreach_in_collection seq $all_seq {
    set lib_cell [get_attr $seq lib_cell ]
    foreach_in_collection lib $lib_cell {
      set lib_ck_pin_list [get_lib_pins -of_objects $lib -quiet -filter "clock==true && direction==in"]
      foreach_in_collection ck_pin $lib_ck_pin_list {
        set ck_pin_name [get_attr $ck_pin full_name]
        set pin_name [ regsub {.*/} $ck_pin_name "" ]
        set cell_ck_pin [get_pins -of_objects $seq -filter "direction==in && lib_pin_name==$pin_name" -quiet]

        set find_icg 0
        foreach_in_collection pin $cell_ck_pin {
          set drive_cell [get_cell [all_fanin -continue_trace generated_clock_source -to [get_pins $pin] -flat -only_cells ] -filter "is_integrated_clock_gating_cell==true" -quiet]
          if { $drive_cell != "" } {
           set find_icg 1
           break
          }
        }
      }
    }

    if { $find_icg == 0 } {
      set seq_name [get_attr $seq full_name]
      incr no_gated_dff
      lappend no_gated_dff_list $seq_name
    }
  }

  ###
  ### print result
  ###
  if {$total_seq != 0 } {
    set ratio [format {%0.2f} [expr $no_gated_dff * 100.0 / $total_seq ] ]
  } else {
    set ratio 0
  }
  puts $file_o "=============================================================="
  puts $file_o "== total_DFF= $total_seq, no gated DFF= $no_gated_dff (${ratio}%)"
  puts $file_o "=============================================================="
  for {set i 0 } {$i < [llength $no_gated_dff_list] } {incr i } {
    set name [lindex $no_gated_dff_list $i]
    puts $file_o "$name"
  }

  close $file_o
}

