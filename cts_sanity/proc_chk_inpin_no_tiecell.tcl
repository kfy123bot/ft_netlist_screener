proc proc_chk_inpin_no_tiecell {file_name} {

    set file_o [open $file_name w]

    set all_in_pins [get_pins -hier -filter "direction==in && is_hierarchical==false"]
    set constant_pins [filter_collection $all_in_pins "defined(constant_value)"]

	# case 1
    set no_nets [filter_collection $constant_pins "!defined(net)"]
    foreach_in_collection no_net $no_nets {
        puts $file_o "[get_object_name $no_net]"
    }
    
	# case 2
    foreach_in_collection p $constant_pins {
        set net [get_nets -quiet -of $p]
        if {[sizeof_collection $net]==0 || [get_attribute $net number_of_leaf_drivers]==0} {
            #append_to_collection no_tie_pins $p
            puts $file_o "[get_object_name $p]"
        }
    }



  close $file_o
}

