

awk -F" " '$(NF-2)> 10000 {print $1 " " $2" " $(NF-2) }' filtered_output_exec_10iter_sameline.txt  > loops_to_run_with_ice.txt
