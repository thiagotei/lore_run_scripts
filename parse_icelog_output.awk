#!/usr/bin/awk -f
BEGIN {}  # Begin section
/Starting.../{f=1;}# Loop section
/Done!/{print s;f=s=""}f{s=s?s OFS $0:$0}
END{}     # End section

