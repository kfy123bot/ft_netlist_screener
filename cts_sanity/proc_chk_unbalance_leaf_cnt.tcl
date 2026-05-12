proc proc_chk_unbalance_leaf_cnt {file_name subsys_list include_genclk_leaf} {

  global array LEAF_CNT
  global array RESULT
  array unset LEAF_CNT
  array unset RESULT

  set file_o [open $file_name w]

  ################################################
  ## remove subsys from list if it is hard marco
  ################################################
  for {set i [expr [llength $subsys_list] - 1 ] } { $i >=0 } { set i [expr $i - 1] } {
    set subsys_name [lindex $subsys_list $i]
    set is_hier [get_attr [get_cell $subsys_name -quiet] is_hierarchical -quiet]
    if { ($is_hier=="" ) || ($is_hier=="false") } {
#      echo "remove $subsys_name"
      set subsys_list [lreplace $subsys_list $i $i ]
    }
  }

  ################################################
  ####### start to check lead is in which subsys
  ################################################
  foreach_in_collection ck [all_clocks] {
    proc_reset_array $subsys_list
    set ck_name [get_attr $ck full_name]
    set all_reg [proc_find_leaf $ck_name $include_genclk_leaf ""]
    foreach_in_collection reg $all_reg {
      set reg_in_subsys 0
      set reg_name [get_attr $reg full_name]
      for {set i 0 } { $i < [llength $subsys_list]} { incr i } {
        set subsys_name [lindex $subsys_list $i]
        if { [regexp $subsys_name $reg_name] } {
          set reg_in_subsys 1
          incr LEAF_CNT($subsys_name)
        }
      }
      if {$reg_in_subsys==0} { incr LEAF_CNT(TOP) }
    }

    proc_record_unbalance_leaf_result $ck_name
  }

  proc_print_unbalance_leaf_result $file_o
  close $file_o
  array unset LEAF_CNT
  array unset RESULT

}

proc proc_find_leaf {ck_name include_genclk_leaf all_reg} {

  set all_reg [add_to_collection $all_reg [get_clock_network_objects -type register -include_clock_gating_network $ck_name]]
  if {$include_genclk_leaf==0 } {
    return $all_reg
  } else {
    foreach_in_collection gclk [get_attr [get_clock $ck_name] generated_clocks -quiet] {
      set gclk_name [get_attr $gclk full_name]
      set all_reg [proc_find_leaf $gclk_name $include_genclk_leaf $all_reg]
    }
  }

  return $all_reg

}
proc proc_print_unbalance_leaf_result {file_o} {
  global array RESULT

 set arr_list [list]
  foreach {key value} [array get RESULT] {
    lappend arr_list [list $key $value]
  }
  if {[llength $arr_list] > 0} {
    puts $file_o "==========================================================="
    puts $file_o "max/min_ratio clock_name max_cnt min_cnt subsys(leaf_cnt) "
    puts $file_o "==========================================================="
  }
  set new_list [lsort -integer -decreasing -index 1 $arr_list]
  for {set i 0} {$i < [llength $new_list]} {incr i } {
     set name [lindex [ lindex $new_list $i] 0]
     set value [lindex [ lindex $new_list $i] 1 ]
     puts $file_o "$name"
  }
}

proc proc_record_unbalance_leaf_result {ck_name} {

  global array LEAF_CNT
  global array RESULT

  set subsys_cnt 0
  foreach {key value} [array get LEAF_CNT] {
    if {$value != 0 } {incr subsys_cnt }
  }

  ## only print result for subsys_cnt >1
  if {$subsys_cnt > 1 } {
    set max_cnt 0
    set min_cnt 99999999
    set content ""
    ### find max/min leaf cnt in subsys
    foreach {key value} [array get LEAF_CNT] {
      if {$value != 0 } {
        if {$value > $max_cnt} {
          set max_cnt $value
          set max_subsys $key
        } elseif { $value < $min_cnt } {
          set min_cnt $value
          set min_subsys $key
        }
        lappend content $key ($value)
      }
    }

    ### record result
    set ratio [expr $max_cnt/$min_cnt ]
    set name "$ratio $ck_name $max_cnt $min_cnt $content"
    set RESULT($name) $ratio
  }

}
proc proc_reset_array {subsys_list} {

  global array LEAF_CNT

  for {set i 0 } { $i < [llength $subsys_list]} { incr i } {
    set subsys_name [lindex $subsys_list $i]
    set LEAF_CNT($subsys_name) 0
  }

  set LEAF_CNT(TOP) 0
}

