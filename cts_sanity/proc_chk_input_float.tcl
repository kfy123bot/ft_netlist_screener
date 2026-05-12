proc proc_chk_input_float {file_name} {

    set file_o [open $file_name w]

    set all_input_pins [get_pins -hier -filter "direction==in && is_hierarchical==false"]

    set no_fanin_pins {}
    foreach_in_collection p $all_input_pins {
        set net [get_nets -quiet -of $p]
        if {[sizeof_collection $net]==0 || [get_attribute $net number_of_leaf_drivers]==0} {
            append_to_collection no_fanin_pins $p
        }
    }

    set floating_input_pins [filter_collection $no_fanin_pins "!defined(constant_value)"]

    foreach_in_collection p $floating_input_pins {
        set name [get_attr $p full_name]
        puts $file_o "$name "
    }

    close $file_o
}

