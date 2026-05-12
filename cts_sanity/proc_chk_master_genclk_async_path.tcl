proc proc_chk_master_genclk_async_path {file_name} {

  global array ASYNC_CK
  set file_o [open $file_name w]

  ##### build async/sync table from check_timing clock_crossing
  proc_build_async_sync_table
#  proc_print_relation_table $file_o

  ##### check result
  foreach_in_collection ck [get_clock *] {
    set ck_name [get_attr $ck full_name]
    set gen_clk_list [get_attr $ck generated_clocks -quiet]
    proc_chk_m_g_relation $ck_name $gen_clk_list $file_o
  }

  close $file_o
  array unset ASYNC_CK
}

proc proc_chk_m_g_relation {master_clk gen_ck_list file_o} {

  global array ASYNC_CK

  foreach_in_collection gen_clk $gen_ck_list {
    set gen_ck_name [get_attr $gen_clk full_name -quiet]
    if { [info exists ASYNC_CK($gen_ck_name)] && ([lsearch $ASYNC_CK($gen_ck_name) $master_clk] != -1)} {
      puts $file_o "master_clk= $master_clk and gen_clk= $gen_ck_name has been set as async"
    }
    #### continues to trace gen_clk
    set clk_list [get_attr $gen_clk generated_clocks -quiet]
    proc_chk_m_g_relation $master_clk $clk_list $file_o
  }


}

proc proc_print_relation_table {file_o} {

  global array ASYNC_CK

  foreach_in_collection ck [get_clock *] {
    set ck_name [get_attr $ck full_name -quiet]
    puts $file_o "clock= $ck_name"
    if {[info exists ASYNC_CK($ck_name)]} {
      puts $file_o "async= $ASYNC_CK($ck_name)"
    }
  }

}

proc proc_build_async_sync_table {} {

  global array ASYNC_CK
  array unset ASYNC_CK

  redirect -variable rpt {check_timing -override_defaults clock_crossing -verbose}
  if {[regexp -- {--------\n(.*)\n\ncheck_timing succeeded} $rpt dummy list]} {
    foreach line [split $list "\n"] {
      regexp {^([^ ]+) +(.+?)$} $line dummy from_clock to_clocks
      regsub -all -- {[,#]} $to_clocks {} to_clocks
      #echo "$to_clocks"
      foreach to_clock $to_clocks {
        # filter virtual clocks
        if {[regexp {^(.*)\*$} $to_clock dummy to_clock]} {
          ## check if it's already been set as sync paths
          if { !([info exists ASYNC_CK($from_clock) ] && ([lsearch $ASYNC_CK($from_clock) $to_clock] != -1 )) } {
              lappend ASYNC_CK($from_clock) $to_clock
              lappend ASYNC_CK($to_clock) $from_clock
          }
        } else {
#          ## check if it's already been set as async paths
#          if {[info exists ASYNC_CK($from_clock) ] && ([lsearch $ASYNC_CK($from_clock) $to_clock] != -1) } {
#              ## remove async relation
#              echo "Warning: set $from_clock -> $to_clock as sync , although $to_clock -> $from_clock is defined as async "
#              set index [lsearch ASYNC_CK($from_clock) $to_clock]
#              set ASYNC_CK($from_clock) [lreplace $ASYNC_CK($from_clock) $index $index ]        
#              set index [lsearch ASYNC_CK($to_clock) $from_clock]
#              set ASYNC_CK($to_clock) [lreplace $ASYNC_CK($to_clock) $index $index ]                             
#          } 
#          ## check if it's already been set as sync
#          if { !([info exists SYNC_CK($from_clock) ] && ([lsearch $SYNC_CK($from_clock) $to_clock] != -1 )) } {
#              lappend SYNC_CK($from_clock) $to_clock
#              lappend SYNC_CK($to_clock) $from_clock
#          }
        }

      }
    }
  } else {
    #error "could not obtain clock crossings through 'check_timing -override_defaults {clock_crossing}'"
  }

}

