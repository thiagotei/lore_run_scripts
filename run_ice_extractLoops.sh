#!/bin/bash

BASEDIR=`pwd`
ICEBIN=/home/tteixei2/thiago/ice-personal/ice-locus-opentuner.py
NTESTS=5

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
	loopfile=${loopstr%%.vec}_loop.c
	echo Starting... $dirstr $loopfile $loopstr
	# Change locus file
	sed -i "s#VECFILENAME#${loopstr}#g" scop.locus
	
	# Run
	cmd="$ICEBIN -f $loopfile -t scop.locus -o suffix --search --ntests $NTESTS --debug --tfunc mytiming.py:getTimingMatMul"
	echo $cmd
	$cmd
	echo $dirstr $loopfile Done!
	cd $BASEDIR
done  < $1
