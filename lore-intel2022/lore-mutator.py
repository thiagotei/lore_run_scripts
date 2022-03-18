#!/usr/bin/env python
import os
import stat
import shutil
import re
import argparse
import subprocess
import multiprocessing
from Cheetah.Template import Template

script_dir=os.path.dirname(os.path.realpath(__file__))
template_dir=os.path.join(script_dir, 'templates')

def instantiate_template(template_file, names, out_dir, outfile_name):
    scop_template = Template.compile(file=os.path.join(template_dir, template_file))
    scop_def = scop_template(searchList=[names])
    full_filename=os.path.join(out_dir, outfile_name)
    print(scop_def, file=open(full_filename, 'w'))
    return full_filename

# Execution scheme:
# 
# Given original file <file>
# save <file> to <file>.orig to restore at the end
#
# Change, in place, file <file> original pragma to ICE pragma  (<file> now updated to contain ICE pragma)
# Copy <file> to <file>.iceorig
# Invoke LORE with <file> as input and suffix .opt so output <file>.opt
# In build command (NOT IN PYTHON SCRIPT), 
#   mv <file>.opt to <file>
#   proceed to normal building procedure (so LORE output file will be used)
#   cp <file>.iceorig to <file> to restore it for next steps of search
# after all is done
#   mv <file>.orig <file>
def run(run_dir, vec_mode, src_file):
    num_cores = multiprocessing.cpu_count()
    old_layout = os.path.split(run_dir)[1] == 'extractedLoops'

    #src_file='bt.c_compute_rhs_line1892_loop.c'
    #src_file='bt.c_compute_rhs_line1907_loop.c'
    iceorig_file=src_file+'.iceorig'
    locus_outfile_suffix='.opt'
    opt_file=re.sub('\.c$',f'{locus_outfile_suffix}.c', src_file)
    codelet_name=re.sub('_loop\.c$','', src_file) if old_layout else re.sub('_loop\.c\.0\.c$','', src_file)
    exe_file=codelet_name+"."+vec_mode
    build_cmd_sh_file='buildcmd.sh'
    run_cmd_sh_file='runcmd.sh'
    timing_script_file='loreTiming.py'
    timing_fn_name='getTiming' if old_layout else 'getTimingNew'

    # Names for template instantiation
    names = {
        "src_file": src_file, "iceorig_file": iceorig_file, "opt_file": opt_file, "exe_file": exe_file, 
        "build_cmd_sh": build_cmd_sh_file, "run_cmd_sh": run_cmd_sh_file,
        "build_cmd": f"make CC=icc CCFAMILY=icc ./{exe_file}",
        "run_cmd": f"taskset -c {num_cores-1} ./{exe_file} ../input 100",
        "orig_build_type_name": "orig", "opt_build_type_name": "opt",
        "timing_script_file": timing_script_file, "timing_fn_name": timing_fn_name
    }

    instantiate_template('scop.locus.template', names, run_dir,"scop.locus")
    full_build_cmd_sh_file = instantiate_template(build_cmd_sh_file+'.template', names, run_dir, build_cmd_sh_file)
    full_run_cmd_sh_file = instantiate_template(run_cmd_sh_file+'.template', names, run_dir, run_cmd_sh_file)
    os.chmod(full_build_cmd_sh_file, stat.S_IRWXU)
    os.chmod(full_run_cmd_sh_file, stat.S_IRWXU)
    instantiate_template(timing_script_file+'.template', names, run_dir, timing_script_file)

    full_src_file=os.path.join(run_dir, src_file)
    restore_src_file=src_file + '.orig'
    full_iceorig_file=os.path.join(run_dir, iceorig_file)


    shutil.copy2(full_src_file, os.path.join(run_dir, restore_src_file)) # save restore file
    with open(full_src_file, 'r') as rd:
        lines = rd.readlines()
    with open(full_src_file, 'w') as wr:
        for line in lines:
            line = re.sub('#pragma scop', '#pragma @ICE loop=scop', line)
            line = re.sub('#pragma endscop', '', line)
            wr.write(line)
    # full_src_file now have ICE pragma instead
    # save to iceorig file.  Note this file will be used by build_cmd scrpt to restore it after each Locus search step
    shutil.copy2(full_src_file, full_iceorig_file) 

    # Locus will invoke build_cmd script and that script will make use of full_iceorig_file to restore back to full_src_file
    subprocess.run([f'ice-locus-opentuner.py -f {src_file} '
                    f'-t scop.locus -o suffix --search --ntests 5 --tfunc {timing_script_file}:{timing_fn_name} '
                    f'--suffixinfo {codelet_name}  --equery --no-applyDFAOpt --suffix {locus_outfile_suffix}' ], 
                    shell=True, cwd=run_dir)
    shutil.copy2(os.path.join(run_dir, restore_src_file), full_src_file)  # restore original file

def main(): 
    parser = argparse.ArgumentParser(description='LORE Mutator based on Locus Tool.') 
    parser.add_argument('--run-dir', type=str, required=True)
    parser.add_argument('--loop-src-file', type=str, required=True)
    parser.add_argument('--vec-mode', type=str, choices=['novec', 'sse', 'avx', 'avx2'], default='sse')
    args = parser.parse_args()

    run(args.run_dir, args.vec_mode, args.loop_src_file)

if __name__ == "__main__": 
    main()