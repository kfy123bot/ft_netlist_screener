proc proc_chk_ck_group {file_name } {

  set file_o [open $file_name w]

  ##### build clock group
  proc_parse_ck_group $file_o

  ##### check result
  foreach_in_collection ck [get_clock *] {
    set ck_name [get_attr $ck full_name]
    set gen_clk_list [get_attr $ck generated_clocks -quiet]
    proc_chk_m_g_ckgroup $ck_name $gen_clk_list $file_o
  }
  close $file_o
  proc_reset_ck_group_array
}

proc proc_reset_ck_group_array {} {

  global array CK_GRP
  global array GRP_LIST
  array unset CK_GRP
  array unset GRP_LIST


}

proc proc_chk_m_g_ckgroup {master_clk gen_ck_list file_o} {

  global array CK_GRP

  foreach_in_collection gen_clk $gen_ck_list {
    set gen_ck_name [get_attr $gen_clk full_name -quiet]
    if { $CK_GRP($gen_ck_name) != $CK_GRP($master_clk) } {
      puts $file_o "Error: master_ck $master_clk & gen_clk $gen_ck_name are not in the same clock group !"
    }
    #### continues to trace gen_clk
    set clk_list [get_attr $gen_clk generated_clocks -quiet]
    proc_chk_m_g_ckgroup $master_clk $clk_list $file_o
  }


}

proc proc_parse_ck_group {file_o} {

  global array CK_GRP
  global array GRP_LIST
  array unset CK_GRP
  array unset GRP_LIST


  ##################################################
  #### Step 1                                 ######
  #### parsing current clock group infor      ######
  ##################################################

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
            puts $file_o "Error: clock $ck exists in more than one clock group "
            set org_num $CK_GRP($ck)
            if { [llength $GRP_LIST($org_num)] > [llength $ck_list] } {
              set CK_GRP($ck) $grp_num
              lappend GRP_LIST($grp_num) $ck
              set org_index [lsearch $GRP_LIST($org_num) $ck]
              set GRP_LIST($org_num) [lreplace $GRP_LIST($org_num) $org_index $org_index ]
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

  ##################################################
  #### Step 2                                 ######
  #### adding missing clock into clock group  ######
  ##################################################
  foreach_in_collection ck [get_clock *] {
    set ck_name [get_attr $ck full_name]
    if {![info exists CK_GRP($ck_name)]} {
      echo "cant find clock $ck_name from clock_group"
      set CK_GRP($ck_name) $grp_num
      incr grp_num
    }
  }


}

