proc proc_chk_basic_qa {file_name presta} {

  global array TRACED_CELL
  global array ALL_CK_PIN
  global array MAX_CNT
  global array MAX_CNT_CELL
  global array MIN_CNT
  global array MIN_CNT_CELL
  proc_reset_basic_qa_array

  set file_o [open $file_name w]

  if { $presta == 1 } {
    puts $file_o "clock, frequency, register, ICG, comb, buffer, reg/ICG, buf/reg, buf/ICG "
  } else {
    puts $file_o "clock, frequency, register, ICG, comb, buffer, reg/ICG, buf/reg, buf/ICG, latency, skew, transition, max_level_cnt, min_level_cnt, max_dis, min_dis, max_latency_pin, min_latency_pin, max_trans_pin, max_level_cell, min_level_cell, max_dis_pin, min_dis_pin"
  }

  ##### 
  foreach_in_collection ck [all_clocks]  {

    set ck_name  [get_attr $ck full_name]
    set ck_period [get_attr $ck period -quiet]
    if {$ck_period == "" || $ck_period ==0 } { set ck_period 1000 }
    set freq [expr int(1000 / $ck_period) ]
    set all_pin  [get_pins [get_clock_network_objects -type pin -include_clock_gating_network $ck] -filter "is_port==false && is_three_state==false" -quiet]
    set all_buf_cnt  [sizeof_collection [get_cell -quiet [get_clock_network_objects -type cell -include_clock_gating_network $ck] -filter "number_of_pins==2"]]
    set all_comb_cnt [sizeof_collection [get_cell -quiet [get_clock_network_objects -type cell -include_clock_gating_network $ck] -filter "is_combinational==true"]]
    set all_icg_cnt  [sizeof_collection [get_cell -quiet [get_clock_network_objects -type cell -include_clock_gating_network $ck] -filter "is_integrated_clock_gating_cell==true" ]]
    set all_seq_list [get_cell -quiet [get_clock_network_objects -type register -include_clock_gating_network $ck] -filter "is_integrated_clock_gating_cell==false" ]
    set all_seq_cnt  [sizeof_collection $all_seq_list]
    set all_ck_pin  [get_pins -quiet [get_clock_network_objects -type pin -include_clock_gating_network $ck] -filter "is_port==false && is_three_state==false && is_clock_pin==true && direction==in"]

    if { $presta == 0 } {

      #####################
      ### get long/min distance leaf information
      #####################
      if { $all_seq_cnt == 0 } {
        set max_dis "NA"
        set min_dis "NA"
        set max_dis_pin "NA"
        set min_dis_pin "NA"
      } else {
        set max_dis 0
        set min_dis 9999999
        set max_dis_pin "NA"
        set min_dis_pin "NA"

        #### check source location
        foreach_in_collection source_obj [get_attr $ck sources -quiet] {
          set s_name [get_attr $source_obj full_name]
          set root_x [get_attr $source_obj x_coordinate -quiet]
          set root_y [get_attr $source_obj y_coordinate -quiet]
          if { ($root_x == "" ) || ($root_y == "") } {
            if { [get_port $source_obj -quiet] != "" } {
              set pin_list [ all_fanout -from $source_obj -pin_levels 2 -flat ]
              foreach_in_collection pin $pin_list {
                if {[get_pin $pin -quiet -filter "direction==out"] != ""} {
                  set root_x [get_attr $pin x_coordinate -quiet ]
                  set root_y [get_attr $pin y_coordinate -quiet ]
                  break
                }
              }
            }
          }
        }

        if {$root_x!="" && $root_y!="" } {
          #### check leaf pin location
          set all_ck_pin  [get_pins [get_clock_network_objects -type pin -include_clock_gating_network $ck] -filter "is_port==false && is_three_state==false && direction==in && is_clock_pin==true" -quiet]
          foreach_in_collection load_pin $all_ck_pin {
            set is_seq [get_cell -of_objects $load_pin -quiet -filter "is_integrated_clock_gating_cell==false && is_sequential==true "]
            if { $is_seq != "" } {
              set load_pin_name [get_attr $load_pin full_name]
              set load_x [get_attr $load_pin x_coordinate -quiet ]
              set load_y [get_attr $load_pin y_coordinate -quiet ]
              if {$load_x!="" & $load_y != "" } {
                set total_dis [expr (abs($root_x - $load_x) + abs($root_y - $load_y) )/ 1000]
                if {$total_dis > $max_dis} {
                  set max_dis $total_dis
                  set max_dis_pin $load_pin_name
                }
                if {$total_dis < $min_dis} {
                  set min_dis $total_dis
                  set min_dis_pin $load_pin_name
                }
              }
            }
          }
        } else {
          set $max_dis "NA"
          set $min_dis "NA"
          set $max_dis_pin "NA"
          set $min_dis_pin "NA"
        }
      }

      #####################
      ### get transition infor
      #####################
      set max_trans 0
      foreach_in_collection load_pin $all_pin {
        set trans [get_attr $load_pin actual_transition_max -quiet]
        if { $trans > $max_trans } {
          set max_trans $trans
          set max_trans_pin [get_attr $load_pin full_name]
        }
      }

      #####################
      ### get level
      #####################

      array unset TRACED_CELL
      array unset ALL_CK_PIN
      set MAX_CNT($ck_name) 0
      set MAX_CNT_CELL($ck_name) "NA"
      set MIN_CNT($ck_name) 99999
      set MIN_CNT_CELL($ck_name) "NA"


      if { $all_seq_cnt == 0 } {
        set MIN_CNT($ck_name) 0
      } else {
        ######################
        ##### step1  record which pin is ck pin belongs to this clock
        ######################
        foreach_in_collection pin $all_pin {
          set pin_name [get_attr $pin full_name]
          set ALL_CK_PIN($pin_name) 1
        }
        ######################
        ##### step2  start to trace load 
        ######################
        set ck_source [get_attr $ck sources -quiet]
        foreach_in_collection root $ck_source {
          set opin [proc_get_root_opin $root]
          proc_trace_level_cnt $opin $ck_name 0
        }
      }

      #### if cant find any level count infor
      if { $MIN_CNT($ck_name) == 99999 } {
        set MIN_CNT($ck_name) 0
      }
      #####################
      ### get latency
      #####################
      if { $all_seq_cnt == 0 } {
          set latency_pin "NA"
          set latency_value "NA"
      } else {
        redirect -variable lat {report_clock_timing -type latency -clock $ck -nosplit }
        if { [regexp {Error:} $lat ] } {
          set latency_pin "NA"
          set latency_value "NA"
        } else {
          set find_start 0
          foreach line [split $lat "\n"] {
            if { [regexp {\-\-\-\-\-\-\-\-\-\-\-\-\-\-\-\-\-\-} $line] } {
              set find_start 1
            } elseif {$find_start==1} {
              set line [regsub {^\s*} $line ""]
              set content [split $line ]
              set index [expr [llength $content] -2 ]
              set latency_pin [lindex $content 0]
              set latency_value [lindex $content $index]
 #             echo "$latency_pin $latency_value"
              break
            }
          }
        }
      }
      #####################
      ### get skew
      #####################
      #####################
      if { $all_seq_cnt == 0 } {
          set skew_max_pin "NA"
          set skew_min_pin "NA"
          set skew_value "NA"
      } else {
        redirect -variable skew {report_clock_timing -type skew -clock $ck -nosplit }
        if { [regexp {Error:} $skew ] } {
          set skew_max_pin "NA"
          set skew_min_pin "NA"
          set skew_value "NA"
        } else {
          set find_start 0
          set find_line1 0
          foreach line [split $skew "\n"] {
            if { [regexp {\-\-\-\-\-\-\-\-\-\-\-\-\-\-\-\-\-\-} $line] } {
              set find_start 1
            } elseif {$find_start==1} {
              set line [regsub {^\s*} $line ""]
              set content [split $line ]
              set skew_max_pin [lindex $content 0]
#              echo "$skew_max_pin"
              set find_line1 1
              set find_start 0
            } elseif {$find_line1 == 1} {
              set line [regsub {^\s*} $line ""]
              set content [split $line ]
              set index [expr [llength $content] -2 ]
              set skew_min_pin [lindex $content 0]
              set skew_value [lindex $content $index]
#              echo "$skew_min_pin $skew_value"
              break
            }
          }
        }
      }
    }

    if {$all_icg_cnt ==0 } {
      set ratio_reg_icg $all_seq_cnt
      set ratio_buf_icg $all_buf_cnt
    } else {
      set ratio_reg_icg [format {%0.2f} [expr $all_seq_cnt*1.0 /$all_icg_cnt]]
      set ratio_buf_icg [format {%0.2f} [expr $all_buf_cnt*100.0 /$all_icg_cnt ]]
    }

   if {$all_seq_cnt==0 } {
      set ratio_buf_reg $all_buf_cnt
    } else {
      set ratio_buf_reg [format {%0.2f} [expr $all_buf_cnt*100.0 /$all_seq_cnt]]
    }

    if { $presta == 1} {
      puts $file_o "$ck_name, $freq, $all_seq_cnt, $all_icg_cnt, $all_comb_cnt, $all_buf_cnt, $ratio_reg_icg, ${ratio_buf_reg}%, ${ratio_buf_icg}%"
    } else {
      puts $file_o "$ck_name, $freq, $all_seq_cnt, $all_icg_cnt, $all_comb_cnt, $all_buf_cnt, $ratio_reg_icg, ${ratio_buf_reg}%, ${ratio_buf_icg}%, $latency_value, $skew_value, $max_trans, $MAX_CNT($ck_name), $MIN_CNT($ck_name), $max_dis, $min_dis, $latency_pin, $skew_min_pin, $max_trans_pin, $MAX_CNT_CELL($ck_name), $MIN_CNT_CELL($ck_name), $max_dis_pin, $min_dis_pin"
    }
  }

  close $file_o
  proc_reset_basic_qa_array
}

proc proc_get_root_opin {root} {

  set is_port [get_ports $root -quiet]
  if {$is_port != "" } {
    set pin_list [ all_fanout -from $root -pin_levels 2 -flat ]
    foreach_in_collection pin $pin_list {
      if {[get_pin $pin -quiet -filter "direction==out"] != ""} {
        set pin_name [get_attr $pin full_name]
        return $pin_name
      }
    }
  } else {
    set opin [get_pin $root -quiet -filter "direction==out"]
    if { $opin != ""} {
      set opin_name [get_attr $root full_name]
      return $opin_name
    } else {
      set opin [get_pin -of_objects [get_cell -of_objects $root -quiet] -quiet -filter "direction==out && is_clock_network==true"]
      set opin_name [get_attr $opin full_name]
      return $opin_name
    }
  }

}

proc proc_trace_level_cnt {opin ck_name level } {

  global array TRACED_CELL
  global array ALL_CK_PIN

  incr level
  ###### stop trace when cell is (1)seq (2)Q.pin is not clock source (generate clk) (3)not icg (4)Q is not in ALL_CK_PIN
  set i_pin_list  [get_pins -leaf -quiet -of_objects [get_nets -top -of_object [get_pins $opin ] -quiet ]  -filter "direction==in && is_port==false"]
  foreach_in_collection i_pin $i_pin_list {
    set i_pin_name [get_attr $i_pin full_name -quiet]
    if { [info exists ALL_CK_PIN($i_pin_name)] } {
      if { ![info exists TRACED_CELL($i_pin_name)] } {
        set TRACED_CELL($i_pin_name) 1
        set cell [get_cell -of_objects $i_pin -quiet]
        set is_dff [get_cell $cell -quiet -filter "is_integrated_clock_gating_cell==false && is_sequential==true"]
        set find_opin_clk_attr 0
        set find_opin_clk_sources 0
        set cell_opin_list [get_pins -of_objects $cell -quiet -filter "direction==out"]
        foreach_in_collection cell_opin $cell_opin_list {
          set cell_opin_name [get_attr $cell_opin full_name]
          if {[info exists ALL_CK_PIN($cell_opin_name) ]} {
            set find_opin_clk_attr 1
            proc_trace_level_cnt $cell_opin $ck_name $level
          }
          if {[get_attr $cell_opin is_clock_source -quiet] == true } {
            set find_opin_clk_sources 1
          }
        }
        #### if all output are not clock attr, means clock stop here
        if { ($is_dff != "") && ($find_opin_clk_attr==0) && ($find_opin_clk_sources == 0) } {
          proc_compare_level_cnt $i_pin_name $level $ck_name
        }
      }
    }
  }


}

proc proc_compare_level_cnt {pin_name level ck_name} {

  global array MAX_CNT
  global array MAX_CNT_CELL
  global array MIN_CNT
  global array MIN_CNT_CELL

  if {$level > $MAX_CNT($ck_name) } {
    set MAX_CNT($ck_name) $level
    set MAX_CNT_CELL($ck_name) $pin_name
  }

  if {$level < $MIN_CNT($ck_name) } {
    set MIN_CNT($ck_name) $level
    set MIN_CNT_CELL($ck_name) $pin_name
  }


}

proc proc_reset_basic_qa_array {} {
  global array TRACED_CELL
  global array ALL_CK_PIN
  global array MAX_CNT
  global array MAX_CNT_CELL
  global array MIN_CNT
  global array MIN_CNT_CELL

  array unset ALL_CK_PIN
  array unset TRACED_CELL
  array unset MAX_CNT
  array unset MAX_CNT_CELL
  array unset MIN_CNT
  array unset MIN_CNT_CELL

}

