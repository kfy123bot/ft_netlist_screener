proc proc_chk_nets_with_multiple_drivers {file_name} {

    set file_o [open $file_name w]

    set all_net [get_nets -h * -top_net_of_hierarchical_group]

    foreach_in_collection net  $all_net {
        set driver_pins [get_pins -quiet -leaf -of_object [get_nets $net] -filter "pin_direction==out"]
        if { [sizeof_collection $driver_pins] > 1 } {
            #echo "net [get_object_name $net] has multiple drivers"
            puts $file_o "[get_object_name $net]"
        }
    }

    close $file_o
}

