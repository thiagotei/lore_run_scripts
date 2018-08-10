#!/bin/bash

#BASE_DIR=/home/zhi/benchmarks/loop_collections
BASE_DIR=/shared/loop_collections_10242017
BENCHDIRS=`ls -1 $BASE_DIR`

for bdir in $BENCHDIRS;
do
	echo "Starting" $bdir "..."
	[ ! -d $bdir ] && continue
	mkdir $bdir
	cd $bdir
	for i in `find ${BASE_DIR}/${bdir} -name extractedLoops`;
	do
		dst=`echo $i | cut -d '/' -f 5-`
		mkdir -p $dst
		echo orig $i dst $dst
		cp  ${i}/*.preproc.c $dst
		cp  ${i}/*_main.c $dst
	done
	for i in `find ${BASE_DIR}/${bdir} -name input`;
	do
		dst=`echo $i | cut -d '/' -f 5-`
		ln -s $i `dirname $dst`
	done
	echo "Ended" $bdir
	cd ..
done

