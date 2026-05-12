proc proc_chk_icg_tie_value {file_name} {

  array unset E_PIN
  array unset TE_PIN

  set file_o [open $file_name w]

  ##### search E/TE tie value
  set all_icg [get_cell -hier * -filter "is_integrated_clock_gating_cell==true"]
  foreach_in_collection icg $all_icg {
    set cell_name [get_attr $icg full_name]
    set e_pin [get_pins -of_objects $icg -filter "lib_pin_name==E" -quiet]
    set te_pin [get_pins -of_objects $icg -filter "lib_pin_name==TE" -quiet]
    if { ($e_pin != "") && ($te_pin != "") } {
      set e_tie_value [get_attr $e_pin constant_value -quiet]
      set te_tie_value [get_attr $te_pin constant_value -quiet]
      if {$e_tie_value != "" } {  set E_PIN($cell_name) $e_tie_value         }
      if {$te_tie_value != "" } { set TE_PIN($cell_name) $te_tie_value         }
    }
  }

  ########################
  ##### print result
  ########################
  ### 1. E=0, TE=0
  puts $file_o "======================================"
  puts $file_o "=== CG.E tie 0 , and CG.TE tie 0   ==="
  puts $file_o "======================================"
  foreach {key value} [array get E_PIN ] {
    if { $value==0 } {
      if { [info exists TE_PIN($key) ]} {
        if {$TE_PIN($key) == 0 } {
          puts $file_o "$key"
        }
      }
    }
  }

  ### 2. E=0, TE not tie
  puts $file_o "======================================"
  puts $file_o "=== CG.E tie 0 , and CG.TE not tie ==="
  puts $file_o "======================================"
  foreach {key value} [array get E_PIN ] {
    if { $value==0 } {
      if { ![info exists TE_PIN($key) ]} {
          puts $file_o "$key"
      }
    }
  }

  ### 3. E=0 , TE tie 1
  puts $file_o "======================================"
  puts $file_o "=== CG.E tie 0 , and CG.TE tie 1  ==="
  puts $file_o "======================================"
  foreach {key value} [array get E_PIN ] {
    if { $value==0 } {
      if { [info exists TE_PIN($key)]} {
        if {$TE_PIN($key) == 1 } {
          puts $file_o "$key"
        }
      }
    }
  }
  ### 4. E=1 , TE=0
  puts $file_o "======================================"
  puts $file_o "=== CG.E tie 1 , and CG.TE tie 0   ==="
  puts $file_o "======================================"
  foreach {key value} [array get E_PIN ] {
    if { $value==1 } {
      if { [info exists TE_PIN($key)]} {
        if {$TE_PIN($key) == 0 } {
          puts $file_o "$key"
        }
      }
    }
  }

  ### 5. E=1 , TE not tie
  puts $file_o "======================================"
  puts $file_o "=== CG.E tie 1 , and CG.TE not tie ==="
  puts $file_o "======================================"
  foreach {key value} [array get E_PIN ] {
    if { $value==1 } {
      if { ![info exists TE_PIN($key)]} {
          puts $file_o "$key"
      }
    }
  }

  ### 6. E=TE=1
  puts $file_o "======================================"
  puts $file_o "=== CG.E tie 1 , and CG.TE tie 1   ==="
  puts $file_o "======================================"
  foreach {key value} [array get E_PIN ] {
    if { $value==1 } {
      if { [info exists TE_PIN($key)]} {
        if {$TE_PIN($key) == 1 } {
          puts $file_o "$key"
        }
      }
    }
  }

  ### 7. E not tie, TE tie1
  puts $file_o "======================================"
  puts $file_o "=== CG.E not tie, and CG.TE tie 1  ==="
  puts $file_o "======================================"
  foreach {key value} [array get TE_PIN ] {
    if { $value==1 } {
      if { ![info exists E_PIN($key)]} {
          puts $file_o "$key"
      }
    }
  }


  close $file_o
  array unset E_PIN
  array unset TE_PIN

}

