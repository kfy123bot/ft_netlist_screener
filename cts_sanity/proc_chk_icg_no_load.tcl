proc proc_chk_icg_no_load {file_name} {

  set file_o [open $file_name w]

  ##### 
  set all_icg [get_cell -hier * -filter "is_integrated_clock_gating_cell==true"]
  foreach_in_collection icg $all_icg {
    set has_load 0
    set cell_name [get_attr $icg full_name]
    foreach_in_collection opin [get_pins -of_objects $icg -filter "direction==out"] {
      set load_cell [all_fanout -quiet -from $opin -flat -endpoints_only -only_cells -continue_trace generated_clock_source]
      foreach_in_collection cell $load_cell {
        set is_seq_cell [get_attr $cell is_sequential -quiet]
        set is_icg_cell [get_attr $cell is_integrated_clock_gating_cell -quiet]
        set seq_name [get_attr $cell full_name]
        if {($is_seq_cell==true ) && ($is_icg_cell==false) && ![string match $cell_name $seq_name] } {
          set has_load 1
          break
        }
      }
    }
    if {$has_load==0} {
      puts $file_o "$cell_name"
    }
  }

  close $file_o
}

