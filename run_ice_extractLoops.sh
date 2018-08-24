#!/bin/bash

BASEDIR=`pwd`
ICEBIN=/home/tteixei2/thiago/ice-personal/ice-locus-opentuner.py
NTESTS=500
#NTESTS=5

trap "exit" INT
while read p;
do
	vars=($p)
	dirstr=${vars[0]}
	loopstr=${vars[1]}
	# Copy timing function
	cp -v mytiming.py $dirstr

	# Copy locus file
	cp -v scop.locus $dirstr

	cd $dirstr
	loopfile=${loopstr%%.vec}_loop.c.preproc.c
	echo Starting... $dirstr $loopfile $loopstr
	# Change locus file
	sed -i "s#VECFILENAME#${loopstr}#g" scop.locus
	
	# Copy to ice so it can be used by original execution.
	# Makefile only accepts _ice.c files :(
	cp -v $loopfile ${loopfile%%preproc.c}preproc_ice.c

	rm -rf opentuner.db *.log rose_tmp-* tmp-*
	# Run
	sfinfoitmp=${loopstr%%.vec}
	sfinfo=${sfinfoitmp##./}
	cmd="$ICEBIN -f $loopfile -t scop.locus -o suffix --search --ntests $NTESTS --tfunc mytiming.py:getTimingMatMul --suffixinfo ${sfinfo}" # --debug"
	echo $cmd
	$cmd
	cp ice.log ${sfinfo}_ice.log
	echo $dirstr $loopfile Done!
	cd $BASEDIR
done  < $1
