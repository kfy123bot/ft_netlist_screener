proc proc_chk_pin_count_distribution {file_name} {

    set file_o [open $file_name w]

    ####################################
    ####################################
    #---set all_cells [get_cells * -hier]
    set all_cells [get_cells * -hierarchical -filter "is_combinational==true||is_sequential==true"]

    set total_inst [sizeof_collection $all_cells]

    array set pin2count {}
    array set cellpin2count {}

    foreach_in_collection inst $all_cells {
        set np [get_attribute $inst number_of_pins]
        set cellname [get_attribute $inst ref_name]
        
        if {[info exists pin2count($np)]} {
            incr pin2count($np)
            lappend cellpin2count($np) $cellname
        } else {
            set pin2count($np) 1
            set cellpin2count($np) [list $cellname]
        }
    }

    puts $file_o "Total cell instance : $total_inst"
    puts $file_o "Pin count distribution (highest to lowest):"

    foreach pc [lsort -integer -decreasing [array names pin2count]] {
        set cnt   $pin2count($pc)
        set cells [lsort -unique $cellpin2count($pc)]
        set pct [format "%.2f" [expr {$cnt * 100.0 / $total_inst}]]
        puts $file_o "   $pc pins : $cnt/$total_inst instances (${pct}%) ; $cells"
    }

    array unset pin2count
    array unset cellpin2count

    close $file_o
}
