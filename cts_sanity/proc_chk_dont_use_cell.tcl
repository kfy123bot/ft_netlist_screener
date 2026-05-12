proc proc_chk_dont_use_cell {file_name} {

    global PROCESS_SETUP
    source ../scripts/${PROCESS_SETUP}/comm_setting_var.tcl

    if {![info exists DONT_USE_CELL_LIST]} {
        set DONT_USE_CELL_LIST           ""
    }

    if {![info exists DONT_USE_CELL_FILTER_LIST]} {
        set DONT_USE_CELL_FILTER_LIST     ""
    }

    append DONT_USE_CELL_LIST   " "  "*SKN* *SKP* BHD* BUFTD*"
    append DONT_USE_CELL_LIST   " "  "*PPNN* G*"
    append DONT_USE_CELL_LIST   " "  "FFGEN* *EDF*"
    append DONT_USE_CELL_LIST   " "  "SDFK* DFK*"
    append DONT_USE_CELL_LIST   " "  "SDFM* DFM*"
    #append DONT_USE_CELL_LIST   " "  "SDFSYN* SDFNSYN* SEDF*"
    append DONT_USE_CELL_LIST   " "  "LVLHL*"

    #append DONT_USE_CELL_LIST   " "  "*D0*BWP*"
    for {set idx 18}  {$idx < 40} {incr idx} {
        append DONT_USE_CELL_LIST   " "  "*D${idx}*BWP*"
    }

    set file_o [open $file_name w]

    foreach dont_use_cell $DONT_USE_CELL_LIST {
        set my_cells [get_cells -hier -quiet -filter "is_hierarchical==false && ref_name=~$dont_use_cell"]

        foreach dont_use_cell_filter $DONT_USE_CELL_FILTER_LIST {
            set filter_cell [lindex $dont_use_cell_filter 0]
            set hier        [lindex $dont_use_cell_filter 1]
            if {$filter_cell == $dont_use_cell} {
                set my_cells [filter_collection $my_cells "full_name!~${hier}*"]
            }
        }

        if { [sizeof_collection $my_cells] != 0 } {
            puts $file_o "#------------------------------"
            puts $file_o "#Error : ${dont_use_cell}"
            puts $file_o "#------------------------------"
            foreach my_cell [get_object_name $my_cells] {
                puts $file_o "[get_attr [get_cells $my_cell] ref_name] $my_cell"
            }
        }
    }

    close $file_o
}

