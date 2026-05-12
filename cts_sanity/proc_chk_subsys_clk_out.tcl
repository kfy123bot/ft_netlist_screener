proc proc_chk_subsys_clk_out {file_name subsys_list} {

  set file_o [open $file_name w]

  ######################################
  ##### check subsys_list 
  ###################################### 
  for {set i 0 } { $i < [llength $subsys_list]} { incr i } {
    set subsys_name [lindex $subsys_list $i]
#    echo " $subsys_name"
    set o_pin [get_pins -of_objects [get_cell $subsys_name -quiet] -quiet -filter "direction==out"]
    foreach_in_collection opin $o_pin {
      set drive_net_is_clock [get_attr [get_net -top -of_objects $opin -quiet] is_clock_network]
      if {$drive_net_is_clock == true } {
        set pin_name [get_attr $opin full_name]
        set ck_list [get_attr [get_pins -quiet -of_objects [get_net -top -of_objects $opin -quiet -segments] -filter "direction==out || direction==inout" -leaf] clocks]
        set clock_name ""
        foreach_in_collection ck $ck_list {
          set ck_name [get_attr $ck full_name]
          lappend clock_name $ck_name
        }
        puts $file_o "$pin_name , clock= $clock_name"
      }
    }
  }
  ######################################
  ##### check subsys_list 
  ###################################### 
  foreach_in_collection oport [get_port * -filter "direction==out && is_clock_network==true" -quiet ] {
    set port_name [get_attr $oport full_name]
    set ck_list [get_attr [get_pins -quiet -of_objects [get_net -top -of_objects $oport -quiet -segments] -filter "direction==out || direction==inout" -leaf] clocks]
    set clock_name ""
    foreach_in_collection ck $ck_list {
      set ck_name [get_attr $ck full_name]
      lappend clock_name $ck_name
    }
    puts $file_o "this design has clock output port: $port_name, clock= $clock_name"
  }

  close $file_o
}

