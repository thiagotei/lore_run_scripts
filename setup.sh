#!/bin/bash

sec_to_ddhhmmss() {
      secs="$1"
            echo $((${secs}/86400))"d "$(date -d "1970-01-01 + ${secs}sec" "+%H:%M:%S")
}

start_time=$(date +%s)
echo setup.sh script started at $(date -d @${start_time})
cd container
./build-local-image.sh
cd ..

# Checkout LORE codelets
CODELET_DIR=/nfs/site/proj/alac/tmp/${USER}/run
echo Checking out codelets under $CODELET_DIR
mkdir -p $CODELET_DIR
pushd $CODELET_DIR
git clone git@gitlab.com:davidwong/lore-codelets.git
popd

#cd lore-codelets
#source /nfs//site/proj/openmp/compilers/intel/2022/Linux/intel64/load.sh 
#./setup.sh
exit

cd container
# Build LORE codelets in container
./run-cmd-container.sh "source /nfs/site/proj/openmp/compilers/intel/2022/Linux/intel64/load.sh; cd $CODELET_DIR; cd lore-codelets; ./setup.sh"
end_time=$(date +%s)
echo setup.sh script finished at $(date -d @${end_time})
echo setup.sh finished in $(sec_to_ddhhmmss $(((end_time - start_time))))
