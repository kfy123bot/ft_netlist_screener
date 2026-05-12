-lib {
  tests/fixtures/cells.lib
}
-netlist {
  tests/fixtures/minimal.v
}
-top top
-max_fanout 2
-max_logic_level 40
-buf BUFX1
-ref NAND2X1
-spare_spec tests/fixtures/spare_list.txt
-clock {
  clk
}
-analog_libpin {
  UBGR_3311_180_FLAT/VBG
}
-opath tests/output
-verbose
