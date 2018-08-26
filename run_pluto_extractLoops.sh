#!/bin/bash
BASE_DIR=`pwd` #"."
BENCHDIRS=`ls -1 $BASE_DIR`
#BENCHDIRS=ALPBench

trap "exit" INT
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
				filebase=${file%%_main.c}
				# run pluto
				plutocmd="timeout 20m polycc ${filebase}_loop.c.preproc.c --tile --prevector --unroll --indent -q "
				$plutocmd
				#echo $file
				if [ $? -eq 0 ]
				then
					path=`pwd`
					echo -n "${path} ${file} YESpluto"
					make clean ${filebase}.vec &>> ${BASE_DIR}/make_results.txt  #/dev/null
					if [ $? -eq 0 ]
					then
						echo -n " YEScompiles! "
						bincmd="./${filebase}.vec ../input 10"
						#ls -la *.vec
						#./${filebase}.vec ../input 10
						bufres=$(${bincmd}) # | awk '/min/{getline; print $3}`
						if [ $? -eq 0 ]
						then
							#echo $bufres
							#meanvalue=`echo ${bufres} | awk '/min/{getline; print $3}' `
							meanvalue=`echo ${bufres} | awk '{print $(NF-2)}' `
							echo -n " YESruns! meanexectime: ${meanvalue}"
						else
							echo -n " NOruns!"
						fi
					else
						echo -n " NOcompiles!"
					fi
				else
					echo -n "${file} NOpluto!"
				fi
				echo " "
			done
			cd $BASE_DIR/$bdir
		done
	fi
	cd $BASE_DIR
done

