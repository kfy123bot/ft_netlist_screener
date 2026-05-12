proc proc_chk_cdc {file_name quick_mode} {

  global array CK_GRP
  global array GRP_LIST
  array unset CK_GRP
  array unset GRP_LIST

  set file_o [open $file_name w]
  set err_file $file_name
  append err_file ".err"
  set file_err_o [open $err_file w]

 ##### build clock group
  set grp_num [proc_build_ck_group]
  ##### add missing clock group into clock group
  proc_add_missing_ck_into_group $grp_num $file_err_o

  ################ print result
#  foreach {key value} [array get GRP_LIST] {
#    echo $value
#  }

  ##### trace all regsiter
#  set all_seq [get_cell bm1840_core/sys_ctrl/u_clkgen_div_gate/u_clk_gpio_db_div/clk_cnt_reg_0_]
#  set all_seq [get_clock_network_objects  -type register  clk_xtal0_ref -include_clock_gating_network]
  set all_seq  [get_cell -hier * -filter "is_integrated_clock_gating_cell==false && is_black_box==false && is_sequential==true"]

  proc_chk_cdc_rule $all_seq $file_o $file_err_o $quick_mode

  close $file_o
  close $file_err_o
}

proc proc_chk_cdc_rule {all_seq file_o file_err_o quick_mode} {


    foreach_in_collection reg $all_seq {
      set reg_name [get_attr $reg full_name -quiet]
      set ipin_list [get_pin -of_objects $reg -quiet -filter "direction==in && is_clock_pin==false"]
      foreach_in_collection ipin $ipin_list {
        set capture_ck2_list [proc_get_ref_ck_list $ipin 1 $file_err_o]
        if {$capture_ck2_list != "" } {
          set drive_pin_list [get_pins [all_fanin -to $ipin -flat -quiet ] -filter "direction==out" -quiet]
          set same_group 0
          foreach_in_collection drive_pin $drive_pin_list {
            set is_seq [get_cell -of_objects $drive_pin -quiet -filter "is_sequential==true"]
            if {$is_seq != "" } {
              set launch_ck_list [proc_get_ref_ck_list $drive_pin 0 $file_err_o]
              if {$launch_ck_list != ""} {
                set same_clk_group [proc_check_ck_list $launch_ck_list $capture_ck2_list $quick_mode $file_o $drive_pin $ipin ]
                if { ($quick_mode==1) && ($same_clk_group==0) } { break }
              }
            }
          }
        }
      }
    }

}

proc proc_check_ck_list { launch_ck_list capture_ck_list quick_mode file_o launch_pin capture_pin} {

  global array CK_GRP
  array unset CAP_CK
  array unset LAUN_CK


  set l_pin_name [get_attr $launch_pin full_name]
  set c_pin_name [get_attr $capture_pin full_name]

  ## for launch clk
  for {set i 0 } {$i < [llength $launch_ck_list] } {incr i} {
    set ck_name [lindex $launch_ck_list $i]
    set ck_grp $CK_GRP($ck_name)
    lappend LAUN_CK($ck_grp) $ck_name
  }

  ## for capture clk
  for {set i 0 } {$i < [llength $capture_ck_list] } {incr i} {
    set ck_name [lindex $capture_ck_list $i]
    set ck_grp $CK_GRP($ck_name)
    lappend CAP_CK($ck_grp) $ck_name
  }

  ## do check
  foreach {key value} [array get LAUN_CK] {
    if { ![info exists CAP_CK($key)] } {
      puts $file_o "$l_pin_name ($launch_ck_list)-> $c_pin_name ($capture_ck_list)"
      return 0
    }
  }

  foreach {key value} [array get CAP_CK] {
    if { ![info exists LAUN_CK($key)] } {
      puts $file_o "$l_pin_name ($launch_ck_list)-> $c_pin_name ($capture_ck_list)"
      return 0
    }
  }

return 1
}

proc proc_get_ref_ck_list {dpin input file_err_o} {

  global array CK_GRP

  set ck_list ""
  set ref_ck_pin [proc_get_ref_cp_pin $dpin $input $file_err_o]
  foreach_in_collection pin [get_pin -quiet -of_objects [get_cell -of_objects $dpin -quiet] -filter "lib_pin_name==$ref_ck_pin"] {
    foreach_in_collection ck [get_attr $pin clocks -quiet] {
      set ck_name [get_attr $ck full_name]
      lappend ck_list $ck_name
    }
  }

  return $ck_list

}

proc proc_get_ref_cp_pin {pin input file_err_o} {

  set pin_name [get_attr [get_pin $pin] full_name]
  set lib_pin_list [get_attr [get_pin $pin] lib_pin -quiet]
  foreach_in_collection lib_pin $lib_pin_list {
    set arc_list [get_lib_timing_arcs -to $lib_pin]
    foreach_in_collection arc $arc_list {
      set sense [get_attribute  $arc sense ]
      set fpin [get_attribute $arc from_lib_pin]
      set from_lib_pin_name [get_attribute $fpin base_name]
      if { $input == 1 } {
        if { [regexp {setup_clk} $sense ] || [regexp {removal_} $sense]} {
          return $from_lib_pin_name
        }
      } else {
        if { [regexp {_edge} $sense ]} {
          return $from_lib_pin_name
        }
      }
    }
  }

  puts $file_err_o "cant find reference clk pin for $pin_name "
  return "NA"

}

proc proc_add_missing_ck_into_group {grp_num file_err_o} {

  global array CK_GRP

  foreach_in_collection ck [get_clock *] {
    set ck_name [get_attr $ck full_name]
    if {![info exists CK_GRP($ck_name)]} {
      puts $file_err_o "cant find clock $ck_name from clock_group"
      set CK_GRP($ck_name) $grp_num
      incr grp_num
    }
  }
}
proc proc_build_ck_group {} {

  global array CK_GRP
  global array GRP_LIST
  array unset CK_GRP
  array unset GRP_LIST

  redirect -variable ck_group {report_clock -group -nosplit }

  set find_async 0
  set find_name 0
  set grp_num 0
  set find_start 0

  foreach line [split $ck_group "\n"] {
    ##### end of line
    if { [regexp {Total physically exclusive groups} $line] } {
      set find_start 0
    }

    ##### start to parse name
    if { ($find_start == 1) } {
      if { [regexp {\-group } $line] } {
        set line [regsub {^\s*-group \{} $line ""]
        set line [regsub {\}\s*} $line ""]
        set ck_list [split $line ]
        foreach ck $ck_list {
          if {![info exists CK_GRP($ck)]} {
            set CK_GRP($ck) $grp_num
            lappend GRP_LIST($grp_num) $ck
          } else {
            set org_num $CK_GRP($ck)
            if { [llength $GRP_LIST($org_num)] > [llength $ck_list] } {
              set CK_GRP($ck) $grp_num
              lappend GRP_LIST($grp_num) $ck
              set org_index [lsearch $GRP_LIST($org_num) $ck]
              set GRP_LIST($org_num) [lreplace $GRP_LIST($org_num) $org_index $org_index "NA_REMOVE_CLK" ]
            }
          }
        }
        incr grp_num
      }
    }

    ##### start to parse line
    if { [regexp {Total asynchronous groups} $line] } {
      set find_start 1
    }
  }

  return $grp_num

}

