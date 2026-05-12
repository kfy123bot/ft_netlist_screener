
proc proc_chk_ck_type {log_filename eco_tcl_filename} {

    #n22 same svt
    set CK_POSTFIX "P140"
    set CK_CELL_LIST [list "30P140" "35P140" "40P140"]

    set log_file_o [open $log_filename w]
    set tcl_file_o [open $eco_tcl_filename w]

    set non_ckcells [filter_collection [get_clock_network_objects -type cell] "is_hierarchical==false && ref_name=~*BWP*"]

    set non_ckcells [filter_collection $non_ckcells "ref_name!~*LVLLH*"]
    set non_ckcells [filter_collection $non_ckcells "ref_name!~*LVLSR*"]
    set non_ckcells [filter_collection $non_ckcells "ref_name!~*PRWDW*"]
    set non_ckcells [filter_collection $non_ckcells "ref_name!~*PRWHS*"]
    set non_ckcells [filter_collection $non_ckcells "ref_name!~*CK*BWP*${CK_POSTFIX}"]

    foreach_in_collection non_ckcell $non_ckcells {
        set inst_name [get_attr $non_ckcell full_name]
        set ref_name  [get_attr $non_ckcell ref_name]
        set cell_area [get_attr $non_ckcell area]

        regexp {(\w+)D(\w+)BWP(\w+)} $ref_name "" footprint driving postfix
        set track [regsub {\d+P\w+} $postfix ""]

        set ck_footprint 0
        if {[regexp -nocase "^BUFFD" $ref_name]} {
            set footprint "CKB"
            set ck_footprint 1
        } elseif {[regexp -nocase "^INVD" $ref_name]} {
            set footprint "CKN"
            set ck_footprint 1
        } elseif {[regexp -nocase "^MUX2D" $ref_name]} {
            set footprint "CKMUX2"
            set ck_footprint 1
        } elseif {[regexp -nocase "^AN2D" $ref_name]} {
            set footprint "CKAN2"
            set ck_footprint 1
        }

        if {![regexp -nocase "${CK_POSTFIX}$" $ref_name] || $ck_footprint} {
            set new_lib_cell ""

            set select_cells ""
            foreach CK_CELL $CK_CELL_LIST {
                append_to_collection select_cells [get_lib_cells -quiet "*/${footprint}D?BWP${track}${CK_CELL}" -filter "area <= $cell_area"]
            }
            if {[sizeof_collection $select_cells] > 0} {
                set max_area 0.0
                foreach_in_collection select_cell $select_cells {
                    set area [get_attr $select_cell area]
                    if {$area >= $max_area} {
                        set new_lib_cell $select_cell
                        set max_area $area
                    }
                }
            } else {
                set select_cells ""
                foreach CK_CELL $CK_CELL_LIST {
                    append_to_collection select_cells [get_lib_cells -quiet "*/${footprint}D?BWP${track}${CK_CELL}"]
                }
                if {[sizeof_collection $select_cells] > 0} {
                    set min_area 1000000.0
                    foreach_in_collection select_cell $select_cells {
                        set area [get_attr $select_cell area]
                        if {$area <= $min_area} {
                            set new_lib_cell $select_cell
                            set min_area $area
                        }
                    }
                } else {
                    echo "Error : $ref_name $inst_name"
                }
            }

            set clock_str ""
            set pins_ck [get_pins -of [get_cells $inst_name] -filter "defined(clocks)"]
            foreach_in_collection pin_ck $pins_ck {
                set clock_name [get_object_name [get_attr $pin_ck clocks]]
                set pin_name [file tail [get_object_name $pin_ck]]
                append clock_str ", $pin_name : $clock_name"
            }

            set new_ref_name [get_attr $new_lib_cell base_name]
            puts $log_file_o "$ref_name $inst_name"
            puts $tcl_file_o "ecoChangeCell -inst $inst_name -cell $new_ref_name ; #$ref_name $clock_str"
            #echo "ecoChangeCell -inst $inst_name -cell $new_ref_name ; #$ref_name"
        }
    }

    close $log_file_o
    close $tcl_file_o
}

