#!/usr/bin/awk -f
BEGIN {}  # Begin section
/YES compiles/{f=1;next}# Loop section
/YES runs/{print s;f=s=""}f{s=s?s OFS $0:$0}
END{}     # End section

