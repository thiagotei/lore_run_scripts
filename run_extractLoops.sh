#!/bin/bash
BASE_DIR=`pwd` #"."
BENCHDIRS=`ls -1 $BASE_DIR`
#BENCHDIRS=ALPBench

for bdir in $BENCHDIRS;
do
	if [ -d $bdir ]
	then
		echo "## Starting" $bdir "..."
		cd $bdir
		for loopsdir in `find . -name extractedLoops`;
		do
			cd $loopsdir
			echo "===" $loopsdir
			#for file in `ls -1 ${loopsdir}/*_main.c`;
			for file in `ls -1 *_main.c`;
			do
				#echo $file
				filebase=${file%%_main.c}
				make clean ${filebase}.vec &> /dev/null
				if [ $? -eq 0 ]
				then
					echo "${file} YES compiles!"
					pwd
					echo ./${filebase}".vec ../input 10"
					#ls -la *.vec
					./${filebase}.vec ../input 10
					if [ $? -eq 0 ]
					then
						echo ${filebase}" YES runs!"
					else
						echo "${filebase} NO runs!"
					fi
				else
					echo "${file} NO compiles!"
				fi
			done
			cd $BASE_DIR/$bdir
		done
	fi
	cd $BASE_DIR
done

