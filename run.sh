#!/bin/bash
cd container
# Run mutator for one LORE codelet in container
# Can just run "run-container.sh" to explore interactively
./run-cmd-container.sh "source /nfs/site/proj/openmp/compilers/intel/2022/Linux/intel64/load.sh; cd runs_and_scripts/lore-intel2022; python lore-mutator.py --run-file test_run.txt"


