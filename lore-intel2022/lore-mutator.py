#!/usr/bin/env python
import datetime
import os
import shutil
import re
import argparse
import subprocess
import multiprocessing
import signal
import json
from json import JSONEncoder
from fdo_lib import LocusRunner

script_dir=os.path.dirname(os.path.realpath(__file__))
template_dir=os.path.join(script_dir, 'templates')

# def instantiate_template(template_file, names, out_dir, outfile_name):
#     scop_template = Template.compile(file=os.path.join(template_dir, template_file))
#     scop_def = scop_template(searchList=[names])
#     full_filename=os.path.join(out_dir, outfile_name)
#     print(scop_def, file=open(full_filename, 'w'))
#     return full_filename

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
def run(helper, full_src_file):
    helper.set_full_src(full_src_file)

    helper.exec_locus()

# def exec_locus(helper):
#     helper.setup_locus_run_dir()

#     helper.set_target()

#     iceorig_file, locus_run_cmd = helper.generate_locus_file_and_scripts()

#     #full_src_file=os.path.join(run_dir, src_file0)
#     run_locus(helper.locus_run_dir, helper.env, helper.full_src_file, iceorig_file, locus_run_cmd, helper)

class LoreLocusRunner(LocusRunner):
    def __init__(self, run_dir, compiler, vec_mode):
        super().__init__()
        self.compiler = compiler
        self.vec_mode = vec_mode
        self.run_dir = run_dir

    def set_full_src(self, full_src_file):
        self.full_src_file = full_src_file
        self.src_dir = os.path.dirname(full_src_file)
        self.src_file = os.path.basename(full_src_file)
        self.num_cores = multiprocessing.cpu_count()
        self.old_layout = os.path.split(self.src_dir)[1] == 'extractedLoops'

    def set_env(self, env):
        self.env = env
        
    def insert_locus_pragma(self, full_src_file):
        insert_locus_pragma(full_src_file, self.old_layout)

    def set_locus_env(self, env):
        env['LORE_CC_VERSION'] = subprocess.run([self.compiler, '--version'], capture_output=True, text=True).stdout.split('\n')[0]
        env['LORE_CC'] = self.compiler
        env['LORE_CXX'] = self.compiler

    # def generate_locus_command(self, dbfile, src_file, locus_outfile_suffix, timing_fn_name, timing_script_file, ntests):
    #     locus_run_cmd, self.locus_file = \
    #         generate_locus_run_cmd(dbfile, src_file, self.suffixinfo, locus_outfile_suffix, timing_fn_name, timing_script_file, ntests, self.preproc_folders)
    #     return locus_run_cmd

    def setup_dep_files(self, full_src_file):
        pass

    def setup_locus_run_dir(self):
        pass

    def finalize_locus_scripts_names(self, names):
        timing_fn_name='getTiming' if self.old_layout else 'getTimingNew'
        return timing_fn_name

    @property
    def build_cmd(self):
        return f"make CC={self.compiler} CCFAMILY={self.compiler} ./{self.exe_file}"

    @property
    def run_cmd(self):
        return f"LD_LIBRARY_PATH=../../../../../common:../../../../../cape-experiment-scripts/utils/codeletProbe:$LD_LIBRARY_PATH taskset -c {self.num_cores-1} ./{self.exe_file} ../input 100"

    @property
    def exe_file(self):
        return self.codelet_name+"."+self.vec_mode

    @property
    def codelet_name(self):
        return re.sub('_loop\.c$','', self.src_file) if self.old_layout else re.sub('_loop\.c\.0\.c$','', self.src_file)

    def set_target(self):
        assert self.full_src_file
        self.set_env(os.environ.copy())

    # Locus run directory is the source directory
    @property
    def locus_run_dir(self):
        return self.src_dir

    @property
    def preproc_folders(self):
        return []

    # Return the suffix info for Locus runs
    @property
    def suffixinfo(self):
        return self.codelet_name 

    
# def run_locus(compiler, full_src_file, run_dir, old_layout, iceorig_file, locus_run_cmd, my_env):
#     full_restore_src_file=full_src_file + '.orig'
#     shutil.copy2(full_src_file, full_restore_src_file) # save restore file

#     insert_locus_pragma(full_src_file, old_layout)
#     # full_src_file now have ICE pragma instead
#     # save to iceorig file.  Note this file will be used by build_cmd scrpt to restore it after each Locus search step
#     full_iceorig_file=os.path.join(run_dir, iceorig_file)
#     shutil.copy2(full_src_file, full_iceorig_file) 

#     set_locus_env(compiler, my_env)
#     subprocess.run(locus_run_cmd, shell=True, cwd=run_dir, env=my_env)
#     shutil.copy2(full_restore_src_file, full_src_file)


def insert_locus_pragma(full_src_file, old_layout):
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

# def generate_locus_file_and_scripts(helper):
#     run_cmd_sh_file, names = generate_run_cmd_sh(helper.src_dir, helper.run_cmd)

#     iceorig_file, locus_outfile_suffix, build_cmd_sh_file = \
#         generate_build_cmd_sh(names, helper.src_dir, helper.src_file, helper.build_cmd, helper.exe_file)

#     #timing_script_file = generate_timing_and_locus_scripts(names, run_dir, build_cmd_sh_file, run_cmd_sh_file, timing_fn_name)
#     timing_fn_name = helper.finalize_locus_scripts_names(names)
#     timing_script_file = generate_timing_and_locus_scripts(names, helper.src_dir, build_cmd_sh_file, run_cmd_sh_file, timing_fn_name)
#     #engine='exhaustive'

#     helper.setup_dep_files(helper.src_file)

#     ntests=500
#     #ntests=50
#     ntests=5
#     #locus_run_cmd, _ = generate_locus_run_cmd(dbfile, src_file, codelet_name, locus_outfile_suffix, timing_fn_name, timing_script_file, ntests)
#     locus_run_cmd = helper.generate_locus_command(helper.db_file, helper.src_file, locus_outfile_suffix, timing_fn_name, timing_script_file, ntests)
                    
#     # returning iceorig_file to be restored by build_cmd script after each Locus search step
#     # Also return locus_run_cmd to be used
#     return iceorig_file, locus_run_cmd

# def generate_run_script(run_dir, num_cores, exe_file):
#     run_cmd = f"LD_LIBRARY_PATH=../../../../../common:../../../../../cape-experiment-scripts/utils/codeletProbe:$LD_LIBRARY_PATH taskset -c {num_cores-1} ./{exe_file} ../input 100"

#     run_cmd_sh_file, names = generate_run_cmd_sh(run_dir, run_cmd)
#     return run_cmd_sh_file,names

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
    helper = LoreLocusRunner(run_dir, args.compiler, args.vec_mode)
    #dbfile=os.path.join(run_dir,'lore-locus.db')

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
        print_state(cur_run_state_dict, helper.dbfile)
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
            run(helper, trimmed_loop_src_file)
            cur_run_state_dict['in_progress'] = None
            cur_run_state_dict['finished'].append(trimmed_loop_src_file)
        # Finished so remove the key
        print(f'Finished all runs')
        log(mutator_dir, f'Finished run for {key} saved to {helper.db_file}')
        for skipped_loop in cur_run_state_dict['skipped']:
            log(mutator_dir, f'\tSkipped:{skipped_loop}')

        run_state_dict.pop(key)
    except KeyboardInterrupt:
        print(f'Interrupted run for {trimmed_loop_src_file}')

    endtime = datetime.datetime.now()
    cur_run_state_dict['start_end_time'].append((starttime, endtime))

    print_state(cur_run_state_dict, helper.db_file)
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
