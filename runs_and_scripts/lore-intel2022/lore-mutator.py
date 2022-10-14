#!/usr/bin/env python
import datetime
import os
import stat
import shutil
import re
import argparse
import subprocess
import multiprocessing
from Cheetah.Template import Template
import signal
import json
from json import JSONEncoder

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
def run(dbfile, compiler, vec_mode, full_src_file):
    run_dir = os.path.dirname(full_src_file)
    src_file = os.path.basename(full_src_file)

    num_cores = multiprocessing.cpu_count()
    old_layout = os.path.split(run_dir)[1] == 'extractedLoops'

    iceorig_file, locus_run_cmd, dbfile = generate_locus_file_and_scripts(dbfile, run_dir, 
        compiler, vec_mode, src_file, num_cores, old_layout)

    #full_src_file=os.path.join(run_dir, src_file0)
    restore_src_file=src_file + '.orig'
    full_iceorig_file=os.path.join(run_dir, iceorig_file)


    shutil.copy2(full_src_file, os.path.join(run_dir, restore_src_file)) # save restore file
    with open(full_src_file, 'r') as rd:
        lines = rd.readlines()
    # change #pragma scop to ICE pragma
    visited_begin_pragma_scop = False
    with open(full_src_file, 'w') as wr:
        for line in lines:
            if re.match('#pragma scop', line):
                if old_layout:
                    # old layout format:
                    # #pragma scop
                    #    for...
                    # so replace pragma in place
                    line = re.sub('#pragma scop', '#pragma @ICE loop=scop', line)
                else:
                    # new layout format:
                    # #pragma scop
                    # {
                    #    for...
                    # }
                    # so insert pragma after bracket
                    line = re.sub('#pragma scop', '', line)
                    visited_begin_pragma_scop = True
            if re.match('{', line) and old_layout is False and visited_begin_pragma_scop is True:
                # write the original bracket line
                wr.write(line)
                # insert the ICE pragma after this bracket
                line = '#pragma @ICE loop=scop\n'
                visited_begin_pragma_scop = False
            line = re.sub('#pragma endscop', '', line)
            wr.write(line)
    # full_src_file now have ICE pragma instead
    # save to iceorig file.  Note this file will be used by build_cmd scrpt to restore it after each Locus search step
    shutil.copy2(full_src_file, full_iceorig_file) 

    my_env=os.environ.copy()
    my_env['LORE_CC_VERSION'] = subprocess.run([compiler, '--version'], capture_output=True, text=True).stdout.split('\n')[0]
    my_env['LORE_CC'] = compiler
    my_env['LORE_CXX'] = compiler
    subprocess.run(locus_run_cmd, shell=True, cwd=run_dir, env=my_env)
    shutil.copy2(os.path.join(run_dir, restore_src_file), full_src_file) 

def generate_locus_file_and_scripts(dbfile, run_dir, compiler, vec_mode, src_file, num_cores, old_layout):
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
        "build_cmd": f"make CC={compiler} CCFAMILY={compiler} ./{exe_file}",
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

    # Locus will invoke build_cmd script and that script will make use of full_iceorig_file to restore back to full_src_file
    #engine='exhaustive'
    engine='opentuner'
    ntests=500
    #ntests=50
    locus_run_cmd = [f'ice-locus-{engine}.py --database {dbfile} -f {src_file} '
                    f'-t scop.locus -o suffix --search --ntests {ntests} --tfunc {timing_script_file}:{timing_fn_name} '
                    f'--suffixinfo {codelet_name}  --equery --no-applyDFAOpt --suffix {locus_outfile_suffix} --debug' ]
                    
    # returning iceorig_file to be restored by build_cmd script after each Locus search step
    # Also return locus_run_cmd to be used
    return iceorig_file, locus_run_cmd, dbfile 

def handler(signum, frame):
    print ('\nPlease press ctrl-C to stop the run to be resumed later')


def main(): 
    signal.signal(signal.SIGTSTP, handler)
    parser = argparse.ArgumentParser(description='LORE Mutator based on Locus Tool.') 
    runChoiceGroup = parser.add_mutually_exclusive_group(required=True)
    runChoiceGroup.add_argument('--loop-src-file', type=str, help='single loop source file')
    runChoiceGroup.add_argument('--run-file', type=str, metavar='RUNFILE', help='file containing loop source file names')
    parser.add_argument('--compiler', type=str, choices=['icc', 'gcc', 'clang', 'icx'], default='icc')
    parser.add_argument('--vec-mode', type=str, choices=['novec', 'sse', 'avx', 'avx2'], default='sse')
    parser.add_argument('--show-status-only', help='show status of mutator without running', action="store_true")
    parser.add_argument('--add-skipping-codelet', help='Add codelet to be skipped (will not start run)', type=str, dest="add_skip_codelet")
    parser.add_argument('--remove-skipping-codelet', help='Remove codelet to be skipped (will not start run)', type=str, dest="remove_skip_codelet")
    args = parser.parse_args()

    mutator_dir=os.path.join(os.getcwd(), '.lore-mutator')

    # One analysis directory will contain a database for multiple codelet runs
    # In the presense of temporary stop and resume feature, the mutator will use the original run directory to 
    # continue analysis
    # The mutator will track the run state as a dictionary
    # { <run file or src file> : { 'rundir': <rundir>, 
    #                  'finished': [<codelet>...<codelet], 
    #                  'skipped': [<codelet>...<codelet>], 
    #                   'in_progress': <codelet>,
    #                   'start_end_time': [(start,end),...,(start,end)] },
    #   ...
    # { <run file or src file> : { 'rundir': <rundir>, 
    #                  'finished': [<codelet>...<codelet], 
    #                  'skipped': [<codelet>...<codelet>], 
    #                   'in_progress': <codelet>,
    #                   'start_end_time': [(start,end),...,(start,end)] }
    # }
    run_state_dict, key, cur_run_state_dict = load_state(mutator_dir, args)

    run_dir = cur_run_state_dict['rundir']
    os.makedirs(run_dir, exist_ok=True)

    # Will be created by Locus
    dbfile=os.path.join(run_dir,'lore-locus.db')

    if args.add_skip_codelet:
        cur_run_state_dict['skipped'].append(args.add_skip_codelet)
        save_state(mutator_dir, run_state_dict)

    if args.remove_skip_codelet:
        cur_run_state_dict['skipped'].remove(args.add_skip_codelet)
        save_state(mutator_dir, run_state_dict)

    if args.show_status_only or args.add_skip_codelet or args.remove_skip_codelet:
        print(f"Finished codelets: {cur_run_state_dict['finished']}")
        print(f"Skipping codelets: {cur_run_state_dict['skipped']}")
        print(f"In progress codelets: {cur_run_state_dict['in_progress']}")
        print_state(cur_run_state_dict, dbfile)
        return

    starttime = datetime.datetime.now()
    if args.run_file is None:
        loop_src_files = [args.loop_src_file]
    else:
        with open(args.run_file) as fp: loop_src_files = fp.readlines()

    try:
        for loop_src_file in loop_src_files: 
            trimmed_loop_src_file = loop_src_file.rstrip()
            if trimmed_loop_src_file in cur_run_state_dict['finished']:
                print(f'Skipping finished codelet {trimmed_loop_src_file}')
                continue
            if trimmed_loop_src_file in cur_run_state_dict['skipped']:
                print(f'Skipping skippable codelet {trimmed_loop_src_file}')
                continue
            if trimmed_loop_src_file == cur_run_state_dict['in_progress']:
                # Clean up previous partial results
                cleanup_run(trimmed_loop_src_file)
            cur_run_state_dict['in_progress'] = trimmed_loop_src_file
            run(dbfile, args.compiler, args.vec_mode, trimmed_loop_src_file)
            cur_run_state_dict['in_progress'] = None
            cur_run_state_dict['finished'].append(trimmed_loop_src_file)
        # Finished so remove the key
        print(f'Finished all runs')
        log(mutator_dir, f'Finished run for {key} saved to {dbfile}')
        for skipped_loop in cur_run_state_dict['skipped']:
            log(mutator_dir, f'\tSkipped:{skipped_loop}')

        run_state_dict.pop(key)
    except KeyboardInterrupt:
        print(f'Interrupted run for {trimmed_loop_src_file}')

    endtime = datetime.datetime.now()
    cur_run_state_dict['start_end_time'].append((starttime, endtime))

    print_state(cur_run_state_dict, dbfile)
    # Following will not save the cur_run_state_dict if the run has been finished as
    # it was popped already.
    save_state(mutator_dir, run_state_dict)

def print_state(cur_run_state_dict, dbfile):
    deltas = [e-s for s,e in cur_run_state_dict['start_end_time']]
    elapased = sum(deltas, datetime.timedelta())

    #elapsed = (endtime - starttime)
    print(f'Mutator executed for {str(elapased)} with following start and end times.')
    for start, end in cur_run_state_dict['start_end_time']:
        print(f'start: {start}, end: {end}')
    print(f'Database file saved at: {dbfile}')

class LoreJSONEncoder(JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime.date) or isinstance(obj, datetime.datetime):
            return obj.isoformat()
        return super().default(obj)

def decode_lore_json(m):
    if 'start_end_time' in m:
        m['start_end_time'] = [(datetime.datetime.fromisoformat(sstr), datetime.datetime.fromisoformat(estr)) for sstr,estr in m['start_end_time']]
    return m

def load_state(mutator_dir, args):
    admin_dir=os.path.join(mutator_dir, 'admin')
    os.makedirs(admin_dir, exist_ok=True)
    run_state_file = os.path.join(admin_dir, 'run_state.json')
    if os.path.exists(run_state_file):
        with open(run_state_file, 'r') as fp:
            run_state_dict=json.load(fp, object_hook=decode_lore_json)
    else:
        run_state_dict = {}
    key = args.loop_src_file if args.run_file is None else args.run_file
    if key not in run_state_dict:
        run_dir=os.path.join(mutator_dir, 'runs', datetime.datetime.now().strftime('%Y-%m-%d_%H-%M'))
        run_state_dict[key] = {'rundir' : run_dir, 'finished': [], 'skipped': [], 
            'in_progress': None, 'start_end_time': []}
    return run_state_dict, key, run_state_dict[key]

def log(mutator_dir, msg):
    admin_dir=os.path.join(mutator_dir, 'admin')
    os.makedirs(admin_dir, exist_ok=True)
    log_file = os.path.join(admin_dir, 'log.txt')
    curtime = datetime.datetime.now().strftime('%Y-%m-%d %T')
    with open(log_file, 'a+') as fp:
        fp.write(f'[{curtime}] {msg}\n')


def save_state(mutator_dir, run_state_dict):
    admin_dir=os.path.join(mutator_dir, 'admin')
    os.makedirs(admin_dir, exist_ok=True)
    run_state_file = os.path.join(admin_dir, 'run_state.json')
    if os.path.exists(run_state_file):
        # backup existing file
        backup_state_file=os.path.join(admin_dir, f'run_state-{datetime.datetime.now().strftime("%Y-%m-%d_%H-%M")}.json')
        shutil.copy2(run_state_file, backup_state_file)
    with open(run_state_file, 'w') as fp:
        json.dump(run_state_dict, fp, cls=LoreJSONEncoder)
# Delete partial information for loop_src_file
def cleanup_run(loop_src_file):
    pass

if __name__ == "__main__": 
    main()
