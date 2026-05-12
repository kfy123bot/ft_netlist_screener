proc proc_list_master_gen_clk {file_name} {

  set file_o [open $file_name w]

  ## record father / child clock relationship
  foreach_in_collection clk [get_clock *] {
    set clk_name [get_attr $clk full_name]
    set is_gen_clk [get_attr $clk is_generated ]
    if {$is_gen_clk == false} {
      set gen_clk [get_attr $clk generated_clocks -quiet]
      if {$gen_clk != ""} {
        set level 0
        set space_line [proc_get_space_line_2 $level]
        puts $file_o "=============================================================================================="
        puts $file_o "$space_line ($level) $clk_name"
        incr level
        foreach_in_collection gclk $gen_clk {
          set g_clk_name [get_attr $gclk full_name]
          proc_trace_gclk $file_o $g_clk_name $level
        }
      }
    }
  }

  close $file_o
}

proc proc_trace_gclk {file_o r_clk_name level } {

   set space_line [proc_get_space_line_2 $level]
   puts $file_o "$space_line -> ($level) $r_clk_name"
   incr level
   set gen_clk [get_attr [get_clocks $r_clk_name] generated_clocks -quiet]
   foreach_in_collection gclk $gen_clk {
     set g_clk_name [get_attr $gclk full_name]
     proc_trace_gclk $file_o $g_clk_name $level
   }


}

proc proc_get_space_line_2 {level} {

  set space " "
  for {set i 0} {$i < [expr $level*4]} { incr i} {
    append space "  "
  }
  return $space
}

