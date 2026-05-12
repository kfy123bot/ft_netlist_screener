
### no_sink means doesn't print sync cell

proc proc_list_ck_struc {folder flatten no_sink} {

  global array ALL_CHILD_CLK
  global array ALL_LEAF_PIN
  global array RECONV_POINT
  global array TRACED_CELL
  global array TRACED_PIN
  global array LEVEL_DIFF
  global array LEVEL_MAX
  global array LEVEL_MIN
  array unset LEVEL_DIFF

  #############################
  ### file handle 
  #############################
  file mkdir $folder
  set file_reconv_has_load [open ${folder}/reconvergence.ws_load.rpt w]
  set file_reconv_no_load [open ${folder}/reconvergence.wo_load.rpt w]
  set file_level_diff_o [open ${folder}/level_difference.rpt w]
  puts $file_level_diff_o "==========================================="
  puts $file_level_diff_o "level_diff max_level min_level clock_name"
  puts $file_level_diff_o "==========================================="

  ##################################
  ### start to trace ck structure
  ##################################
  foreach_in_collection clk [get_clock *] {
    set clk_name [get_attr $clk full_name]
#    echo "$clk_name"
    ### open file for write out
    set file_name [regsub -all {\/} $clk_name "_" ]
    append file_name ".rpt"
    set file_o [open ${folder}/$file_name w]

    puts $file_o "##############################################################################################"
    puts $file_o "##### (type) level est_total_level est_net_level est_cell_level cell_name in -> out (lib_cell)"
    puts $file_o "##############################################################################################"

    ### build all child clock and clock pin list
    array unset RECONV_POINT
    array unset ALL_CHILD_CLK
    array unset ALL_LEAF_PIN
    set LEVEL_MAX($clk_name) 0
    set LEVEL_MIN($clk_name) 9999999
    set ALL_CHILD_CLK($clk_name) 1
    store_clk_pin $clk_name
    build_child_clk $clk_name $flatten
#    print_for_debug $clk_name

    ### start to print result
    foreach_in_collection source_obj [get_attr $clk sources -quiet] {
      array unset TRACED_CELL
      array unset TRACED_PIN
      set s_name [get_attr $source_obj full_name]
      if { [get_port $source_obj -quiet] == "" } {
        set s_ref_name [get_attr [get_cell -of_object $source_obj] ref_name -quiet ]
      } else {
        set s_ref_name "Port"
      }
      puts $file_o "  (R) 0 0 0 0 $s_name ($s_ref_name)"
      print_clk_struc $file_o 1 0 0 $s_name $no_sink $clk_name
    }

    ### print reconvergence point
    proc_print_reconvergence_result $clk_name $file_reconv_has_load $file_reconv_no_load $flatten

    close $file_o

  }

  ### print level difference
  proc_print_level_difference_result $file_level_diff_o

  close $file_reconv_has_load
  close $file_reconv_no_load
  close $file_level_diff_o
  proc_reset_list_ck_structure_array
}

proc proc_reset_list_ck_structure_array {} {
  global array ALL_CHILD_CLK
  global array ALL_LEAF_PIN
  global array RECONV_POINT
  global array TRACED_CELL
  global array TRACED_PIN
  global array LEVEL_DIFF
  global array LEVEL_MAX
  global array LEVEL_MIN
  array unset ALL_CHILD_CLK
  array unset ALL_LEAF_PIN
  array unset RECONV_POINT
  array unset TRACED_CELL
  array unset TRACED_PIN
  array unset LEVEL_DIFF
  array unset LEVEL_MAX
  array unset LEVEL_MIN
}

proc  proc_print_level_difference_result { file_level_diff_o} {

  global array LEVEL_DIFF
  global array LEVEL_MAX
  global array LEVEL_MIN

  foreach {key value} [array get LEVEL_MAX] {
    set level_diff [expr $LEVEL_MAX($key) -$LEVEL_MIN($key)]
    set LEVEL_DIFF($key) $level_diff
  }

  set arr_list [list]
  foreach {key value} [array get LEVEL_DIFF] {
    lappend arr_list [list $key $value]
  }
  set new_list [lsort -integer -decreasing -index 1 $arr_list]
  for {set i 0} {$i < [llength $new_list]} {incr i } {
     set key [lindex [ lindex $new_list $i] 0]
     set value [lindex [ lindex $new_list $i] 1]
     if {$LEVEL_MAX($key) != 0 } {
       puts $file_level_diff_o "$value $LEVEL_MAX($key) $LEVEL_MIN($key) $key"
     }
  }

}

proc proc_print_reconvergence_result {clk_name file_reconv_has_load file_reconv_no_load flatten} {

  global array ALL_LEAF_PIN
  global array RECONV_POINT

   foreach {key value} [array get RECONV_POINT] {

     ### chk if it has fanout loads
     set opin [get_pins -of_objects [get_cell $key] -filter "direction==out" -quiet]
     if {$flatten ==1 } {
       set load_list [all_fanout -quiet -from $opin -flat -endpoints_only -only_cells -continue_trace generated_clock_source]
     } else {
       set load_list [all_fanout -quiet -from $opin -flat -endpoints_only -only_cells]
     }
     foreach_in_collection load_cell $load_list {
       set is_seq_cell [get_attr $load_cell is_sequential -quiet]
       set is_icg_cell [get_attr $load_cell is_integrated_clock_gating_cell -quiet]

       if { ($is_seq_cell==true && $is_icg_cell==false )} {
         set RECONV_POINT($key) 1
         break
       }
     }
   }

   ######################################
   ##### print result1 that has loads
   #######################################
   foreach {key value} [array get RECONV_POINT] {
     if {$value==1} {
       set pin_list ""
       foreach_in_collection ipin [get_pin -of_objects [get_cell $key] -filter "direction==in" -quiet] {
         set pin_name [get_attr $ipin full_name]
         if {[info exist ALL_LEAF_PIN($pin_name)]} {
           set name [regsub -all {.*/} $pin_name ""]
           lappend pin_list $name
         }
       }
       puts $file_reconv_has_load "$clk_name $key $pin_list"
     }
   }

   ######################################
   ##### print result2 that no loads
   #######################################

   foreach {key value} [array get RECONV_POINT] {
     
     if {$value==0} {
       set pin_list ""
       foreach_in_collection ipin [get_pin -of_objects [get_cell $key] -filter "direction==in" -quiet] {
         set pin_name [get_attr $ipin full_name]
         if {[info exist ALL_LEAF_PIN($pin_name)]} {
           set name [regsub -all {.*/} $pin_name ""]
           lappend pin_list $name
         }
       }
       puts $file_reconv_no_load "$clk_name $key $pin_list"
     }
   }

}

proc get_io_output_pin {io} {

####
#### check this port is block port or top IO port
####
  set io_net [get_nets -of_object [get_port $io] -quiet -top]
  set is_io_pin 0
  foreach_in_collection pin [get_pins -leaf -of_objects $io_net -quiet] {
    set is_io [get_pin $pin -filter "direction==inout" -quiet]
    if { $is_io != "" } {
      set is_io_pin 1
      break
    }
  }
  if { $is_io_pin == 1} {
    set pin_list [ all_fanout -from $io -pin_levels 2 -flat ]
    foreach_in_collection pin $pin_list {
      if {[get_pin $pin -quiet -filter "direction==out"] != ""} {
        set pin_name [get_attr $pin full_name]
        return $pin_name
      }
    }
  } else {
    return $io
  }
}

### give root_pin_name (input_pin or IO), print I->O structure
### and give next loads to proc print_clk_struc
proc print_clk_struc {file_o level net_level cell_level root_pin_name no_sink clk_name} {

  global array TRACED_CELL
  global array ALL_LEAF_PIN

  if { [get_port -quiet $root_pin_name ] != ""} {
    set root_pin_name [get_io_output_pin $root_pin_name]
  }

#  set cell_name [get_attr [get_cell -of_object [get_pins $root_pin_name] -quiet] full_name]
#  echo "root pin name : $root_pin_name"

    ## start to trace output load
    if { [get_pins -quiet $root_pin_name -filter "direction==in"] != "" } {
      proc_print_in2out $file_o $root_pin_name $level $net_level $cell_level $no_sink $clk_name
    } else {
      ### root_pin_name is clock root, and it is output pin
      #### calculate net-level (how many buffers are required to drive loads     
      set load_level [proc_cal_net_level $root_pin_name $net_level]
      ### recursive to trace loads
      if {[get_port $root_pin_name -quiet -filter "direction==in"] != "" } {
        set i_pin_list  [get_pins -leaf -quiet -of_objects [get_nets -top -of_object [get_port $root_pin_name -quiet] -quiet ]  -filter "direction==in"]
      } else {
        set i_pin_list  [get_pins -leaf -quiet -of_objects [get_nets -top -of_object [get_pins $root_pin_name -quiet] -quiet ]  -filter "direction==in"]
      }
      foreach_in_collection i_pin $i_pin_list {
        set i_pin_name [get_attr $i_pin full_name]
        if { [info exists ALL_LEAF_PIN($i_pin_name) ] } {
          print_clk_struc $file_o $level $load_level $cell_level $i_pin_name $no_sink $clk_name
        }
      }

    }

}
proc proc_cal_net_level {opin net_level } {


      set load_level 0
      set comb_cnt 0
      set reg_cnt 0
      if {[get_port $opin -quiet -filter "direction==in"] != "" } {
        set i_pin_list  [get_pins -leaf -quiet -of_objects [get_nets -top -of_object [get_ports $opin -quiet] -quiet ]  -filter "direction==in"]
      } else {
        set i_pin_list  [get_pins -leaf -quiet -of_objects [get_nets -top -of_object [get_pins $opin -quiet] -quiet ]  -filter "direction==in"]
      }
      foreach_in_collection i_pin $i_pin_list {
        set is_comb [get_cell -of_objects $i_pin -filter "is_combinational==true" -quiet]
        if {$is_comb != ""} { incr comb_cnt
        } else {incr reg_cnt}
      }

      set lvl 0
      set split_reg [expr abs($reg_cnt/8) ]
      while {$split_reg >= 1 } {
        incr lvl
        set split_reg [expr abs($split_reg/3)]
      }

      set lvl_2 0
      set split_reg [expr abs($comb_cnt/3) ]
      while {$split_reg >= 1 } {
        incr lvl_2
        set split_reg [expr abs($split_reg/3)]
      }

      set load_level [expr $lvl*2 + $lvl_2*2 + $net_level ]

#      set cell_name [get_attr [get_pin $opin] full_name]
#      echo "$cell_name comb_cnt=$comb_cnt reg_cnt=$reg_cnt load_level=$load_level net_level=$net_level , lvl=$lvl lvl_2=$lvl_2"

      return $load_level

}
proc proc_print_in2out {file_o root_pin_name level net_level cell_level no_sink clk_name} {

## I: (1)seq cell: input pin is not clock pin
##    (2)comb cell: output pin is not in ALL_LEAF_PIN list
## S: seq cell, input pin is clock pin, and output pin is not in ALL_LEAF_PIN list
## G: output pin is in ALL_LEAF_PIN and is_clock_source==true
## P: input/output pin all in ALL_LEAF_PIN list
##
  global array ALL_LEAF_PIN
  global array TRACED_CELL
  global array TRACED_PIN
  global array RECONV_POINT
  global array LEVEL_MAX
  global array LEVEL_MIN

  set been_print 0
  set space_line [get_space_line $level]
  set root_lib_pin_name  [get_attr [get_pins $root_pin_name] lib_pin_name]
  set root_cell_name [get_attr [get_cell -of_objects [get_pins $root_pin_name] ] full_name]
  set root_ref_name [get_attr [get_cell $root_cell_name]  ref_name]
  set total_level [expr $net_level + $cell_level]

  ### return "I" if stop at seq.D pin
  set is_seq [get_attr [get_cell -of_object $root_pin_name -quiet ] is_sequential ]
  set is_black_box [get_attr [get_cell -of_object $root_pin_name -quiet ] is_black_box ]
  set lib_cell [get_attr [get_cell -of_object $root_pin_name -quiet ] lib_cell ]
  set root_lib_pin [ regsub {.*/} $root_pin_name "" ]
  set is_lib_ck_pin [get_lib_pins -of_objects $lib_cell -quiet -filter "clock==true && direction==in && full_name=~*\/${root_lib_pin}"]
#  set input_is_ck_pin [get_attr [get_pins $root_pin_name] is_clock_pin]
  if { ($is_seq=="true" ) && ($is_lib_ck_pin=="") && ($is_black_box=="false") } {
    puts $file_o "$space_line (I) $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name ($root_ref_name)"
    set been_print 1
    return
  }

  ##
  set o_pin [get_pins -quiet -of_object [get_cell -of_object $root_pin_name ] -filter "direction==out && is_clock_network==true"]
  set has_ck_output 0
  set has_clk_through 0
  foreach_in_collection pin $o_pin {
    set o_pin_name [get_attr $pin full_name]
    set o_lib_pin_name [get_attr $pin lib_pin_name]
    set has_clk_through 0
    set find_g_clk_from_r_clk 0
    if { [info exists ALL_LEAF_PIN($o_pin_name) ]} {
      set has_ck_output 1
      set is_clock_source [get_attr $pin is_clock_source]
      if { $is_clock_source=="false" } {
        ### check reconvergence
        if { [info exists TRACED_CELL($root_cell_name) ]  && (![info exists TRACED_PIN($root_pin_name)]) } {
          puts $file_o "$space_line (I) $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name ($root_ref_name)"
          puts $file_o "$space_line ==> reconvergence pins "
          set RECONV_POINT($root_cell_name) 0
        } elseif {[info exists TRACED_CELL($root_cell_name) ]  && [info exists TRACED_PIN($root_pin_name)]} {
          puts $file_o "$space_line (I) $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name ($root_ref_name)"
          puts $file_o "$space_line ==> trace twice at the same pin "
        } else {
          set TRACED_CELL($root_cell_name) 1
          set TRACED_PIN($root_pin_name) 1
          proc_print_and_trace_P_load $file_o "P" $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name $o_lib_pin_name $o_pin_name $no_sink $clk_name
        }
        set has_clk_through 1
        set been_print 1

      } else {
        ###
        ### check if this gen_clock is come from root pin
        ###
        ### record input pin clock name
        set r_clk [get_attr [get_pins $root_pin_name] clocks]
        array unset ARRAY_I_CLK
        foreach_in_collection root_m_clk $r_clk {
          set root_m_clk_name [get_attr $root_m_clk full_name ]
          set ARRAY_I_CLK($root_m_clk_name) 1
        }

        set g_clk [get_attr $pin clocks]
        foreach_in_collection o_clk $g_clk {
          set o_clk_name [get_attr $o_clk full_name]
       #   echo "o_clk $o_clk_name"
          ### check if this gen_clock is created at this o_pin
          foreach_in_collection source_pin [get_attr $o_clk sources -quiet] {
            set s_pin_name [get_attr $source_pin full_name]
            if {[string match $s_pin_name $o_pin_name]} {
              foreach_in_collection g_master_clk [get_attr $o_clk master_clock -quiet] {
                set g_m_clk_name [get_attr $g_master_clk full_name]
                if { [info exists ARRAY_I_CLK($g_m_clk_name) ] } {
                  if { [info exists TRACED_CELL($root_cell_name) ]  && (![info exists TRACED_PIN($root_pin_name)]) } {
                    puts $file_o "$space_line (I) $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name ($root_ref_name)"
                    puts $file_o "$space_line ==> reconvergence pins "
                    set RECONV_POINT($root_cell_name) 0
                  } elseif {[info exists TRACED_CELL($root_cell_name) ]  && [info exists TRACED_PIN($root_pin_name)]} {
                    puts $file_o "$space_line (I) $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name ($root_ref_name)"
                    puts $file_o "$space_line ==> trace twice at the same pin "
                  } else {
                    set TRACED_CELL($root_cell_name) 1
                    set TRACED_PIN($root_pin_name) 1
                    proc_print_and_trace_P_load $file_o "G" $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name $o_lib_pin_name $o_pin_name $no_sink $clk_name
                  }
                  set been_print 1
                  set has_clk_through 1
                  set find_g_clk_from_r_clk 1
                  break
                }
              }
            }
            if {$find_g_clk_from_r_clk == 1} {break }
          }
          if {$find_g_clk_from_r_clk == 1} {break }
        }
      }
    }
  }

#  echo "is_seq= $is_seq input_is_ck_pin=$input_is_ck_pin has_ck_output=$has_ck_output no_sink=$no_sink $root_pin_name"
  if { ($has_ck_output==0) || ($has_ck_output==1 && $has_clk_through==0) } {
    if {($is_seq=="true" ) && ($is_lib_ck_pin!="") } {
      if { $no_sink==0 } {
        puts $file_o "$space_line (S) $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name ($root_ref_name)"
        if { $total_level > $LEVEL_MAX($clk_name) } {set LEVEL_MAX($clk_name) $total_level }
        if { $total_level < $LEVEL_MIN($clk_name) } {set LEVEL_MIN($clk_name) $total_level }
        if {$been_print==1} { echo "error: has been printed, and also been set as Sync pin $root_cell_name $root_lib_pin_name" }
      }
    } else {
      puts $file_o "$space_line (I) $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name ($root_ref_name)"
      if {$been_print==1} { echo "error: has been printed, and also been set as ignore pin $root_cell_name $root_lib_pin_name" }
    }
    set been_print 1
  }

  if { $been_print == 0 } { echo "Error: not been printed pin $root_pin_name"  }

}

proc proc_print_and_trace_P_load {file_o type level total_level net_level cell_level root_cell_name root_lib_pin_name o_lib_pin_name o_pin_name no_sink clk_name} {

  global array ALL_LEAF_PIN

  ### print results
  set space_line [get_space_line $level]
  set root_ref_name [get_attr [get_cell $root_cell_name] ref_name -quiet ]
  puts $file_o "$space_line ($type) $level $total_level $net_level $cell_level $root_cell_name $root_lib_pin_name -> $o_lib_pin_name ($root_ref_name)"

  set level [expr $level + 1 ]
  set new_cell_level [proc_count_level $cell_level $root_cell_name]

  ### trace load
#  echo "o_pin_name: $o_pin_name"
  set load_level [proc_cal_net_level $o_pin_name $net_level]

  foreach_in_collection i_pin [get_pins -leaf -quiet -of_objects [get_nets -top -of_object [get_pins $o_pin_name ] -quiet ]  -filter "direction==in"] {
    set i_pin_name [get_attr $i_pin full_name]
    if { [info exists ALL_LEAF_PIN($i_pin_name) ] } {
      print_clk_struc $file_o $level $load_level $new_cell_level $i_pin_name $no_sink $clk_name
    }
  }

}

proc proc_count_level {cell_level cell_name} {

  set is_seq [get_attr [get_cell $cell_name ] is_sequential ]
  set is_latch [get_attr [get_cell $cell_name ] is_integrated_clock_gating_cell ]
  set pin_count [get_attr [get_cell $cell_name] number_of_pins ]

  if { $is_latch == "true" } { set new_cell_level [expr $cell_level + 3 ]
  } elseif { $is_seq == "true" } { set new_cell_level [expr $cell_level + 4 ]
  } elseif { $pin_count == 2 } { set new_cell_level [expr $cell_level + 1 ]
  } elseif { $pin_count > 30 } { set new_cell_level [expr $cell_level + 10 ]
  } else { set new_cell_level [expr $cell_level + 2 ] }

  return $new_cell_level
}

proc get_space_line {level} {

  set space " "
  for {set i 0} {$i < $level} { incr i} {
    append space "  "
  }
  return $space
}

proc print_for_debug {clk_name} {
  global array ALL_LEAF_PIN
  global array ALL_CHILD_CLK

  echo " check clk = $clk_name "
  echo " child clk"
  foreach {key value} [array get ALL_CHILD_CLK ] {
    echo "$key"
  }
  echo " clock pin"
  foreach {key value} [array get ALL_LEAF_PIN ] {
    echo "$key"
  }
}

proc build_child_clk {m_clk_name flatten} {

  global array ALL_CHILD_CLK

  if { $flatten == 1 } {
    foreach_in_collection  clk [get_attr [get_clocks $m_clk_name] generated_clocks -quiet] {
       set gclk_name [get_attr $clk full_name]
#      echo "m_clk: $m_clk_name , g_clk= $clk "
       store_clk_pin $gclk_name
       set ALL_CHILD_CLK($gclk_name) 1
        build_child_clk $gclk_name $flatten
    }
  }

}

proc store_clk_pin {clk_name} {
  global array ALL_LEAF_PIN

  foreach_in_collection pin [get_attr -quiet [get_clock $clk_name] clock_network_pins ] {
    set pin_name [get_attr $pin full_name ]
    set ALL_LEAF_PIN($pin_name) 1
  }

  ### add generated_clk pin into ALL_LEAF_PIN
  ### this can make clock structure treat them as Gen pin, instead of Sync pin
  foreach_in_collection  clk [get_attr [get_clocks $clk_name] generated_clocks -quiet] {
      set source_list [get_attr [get_clock $clk] sources -quiet ]
      foreach_in_collection pin $source_list {
        set pin_name [get_attr $pin full_name ]
        set ALL_LEAF_PIN($pin_name) 1

    }
  }

}

