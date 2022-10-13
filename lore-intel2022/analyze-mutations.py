#!/usr/bin/env python
import argparse
import ast
import datetime
import os
import re
import shutil
import statistics as stat

import icelib.tools.search.resultsdb.models as m
import icelib.tools.search.searchbase as searchbase
import pandas as pd
import numpy as np
from icelib.backend.genlocus import GenLocus
from icelib.frontend.optlang.locus.locusparser import LocusParser
from icelib.frontend.optlang.locus.optimizer import replEnvVars
from icelib.frontend.optlang.optlanginterface import \
    argparser as optlangargparser
from icelib.ice import ICE
from icelib.ice import argparser as iceargparser
from icelib.ice import init_logging as iceinit_logging
from icelib.tools.search.resultsdb.connect import connect
from icelib.tools.search.resultsdb.misc import hashlocusfile
from icelib.util.constants import (ICE_OUTPUT_MODE_INPLACE,
                                   ICE_OUTPUT_MODE_STDOUT,
                                   ICE_OUTPUT_MODE_SUFFIX)
from sklearn.feature_selection import SelectKBest, chi2
from sklearn.feature_selection import mutual_info_classif
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OrdinalEncoder
from sklearn.preprocessing import KBinsDiscretizer
import matplotlib.pyplot as plt


# Got this from dbutils.py of chartscripts
def saveenvvars(se, lfname):
    retinfo = {'lfname': lfname, 'searchtool': se.searchtool}
    envvars = {}
    for evalue in se.envvalues:
        varname = evalue.envvar.name
        if varname not in envvars:
            envvars[varname] = evalue.value 
        else:
            raise RuntimeError(f"Error getting env vars! Multiple values for {varname}!")
        #
    #
    retinfo['envdict'] = envvars
    return retinfo

def main(): 
    parser = argparse.ArgumentParser()
    cmdGroup = parser.add_mutually_exclusive_group(required=True)
    cmdGroup.add_argument('--summarize', help="explore and summarize database", action="store_true")
    cmdGroup.add_argument('--analyze', help="summarize data", metavar='SUMMARIZED_CSV', dest="in_csv_file")
    cmdGroup.add_argument('--regenerate', help="regenerate source code and locus files", metavar='VARIANT_ID', dest="reg_variant_id")

    parser.add_argument('--db-path', type=str, required=False, help="Path to the db")
    #parser.add_argument('--locus-file', type=str, required=True, help="Path to the locus file")
    args = parser.parse_args()

    if args.in_csv_file:
        analyze(args.in_csv_file)
        return

    #tgthash,_ = hashlocusfile(args.locus_file)
    debug = False
    engine, session = connect('sqlite:///'+args.db_path, debug)
    #x = session.query(m.Search,m.LocusFile.locusfilename).join(m.LocusFile).filter(m.LocusFile.hash == tgthash)
    #x = session.query(m.Search,m.LocusFile.locusfilename).join(m.LocusFile).filter(m.LocusFile.hash == tgthash)
    x = session.query(m.Search,m.LocusFile.locusfilename).join(m.LocusFile)
    time_str=datetime.datetime.now().strftime('%Y-%m-%d_%H-%M')
    topdir=os.path.join(os.getcwd(), '.analyze-db', time_str)

    if args.summarize is True:
        summarize_db(session, x, topdir, time_str)
    else:
        # Renerate for a variant
        regenerate(session, x, topdir, int(args.reg_variant_id))

def analyze(in_csv_file):
    df = pd.read_csv(in_csv_file)
    df['expanded_trans_seq'] = df['transformation seq'].apply(lambda x: ast.literal_eval(x).get('scop'))
    df['expanded_trans_seq'] = df['expanded_trans_seq'].apply(lambda x: [] if x is None else x)
    transform_cols = []
    for transform in ['RoseLore.Interchange', 'RoseLoreRef.Unroll', 'RoseLoreRef.Distribute', 'RoseLore.UnrollAndJam', 'RoseLore.Tiling']:
        transform_cols += parse_trans_seq(df, transform)
    X = df[transform_cols]
    oe = OrdinalEncoder()
    oe.fit(X)
    X_enc = oe.transform(X)
    # ['speedup'] as a list important to get the shape right
    y = df[['speedup']]
    #enc = KBinsDiscretizer(n_bins=10, encode="onehot")
    n_bins=100
    enc = KBinsDiscretizer(n_bins=n_bins, encode="ordinal", strategy='uniform')
    y_binned = enc.fit_transform(y)
    X_enc_train, X_enc_test, y_binned_train, y_binned_test = train_test_split(X_enc, y_binned, test_size=0.33, random_state=1)
    find_features(chi2, X_enc_train, X_enc_test, y_binned_train, X.columns)
    find_features(mutual_info_classif, X_enc_train, X_enc_test, y_binned_train, X.columns)
    pass

def find_features(func, X_enc_train, X_enc_test, y_binned_train, feature_names):
    fs = SelectKBest(score_func=func, k='all')
    fs.fit(X_enc_train, y_binned_train.ravel())
    X_enc_train_fs = fs.transform(X_enc_train)
    X_enc_test_fs = fs.transform(X_enc_test)
    info_df = pd.DataFrame({'Transformation': feature_names, 'Importance': fs.scores_}).sort_values(by=['Importance'], ascending=False)
    plt.clf()
    plt.bar(info_df['Transformation'], info_df['Importance'])
    plt.title(f'Transformation importance determined by {func.__name__}')
    #for i in range(len(fs.scores_)):
    #    print(f'{feature_names[i]}: {fs.scores_[i]}')
    plt.xticks(rotation=90)
    plt.tight_layout()
    plt.show()
    plt.savefig(f'/tmp/{func.__name__}.png')

def parse_trans_seq(df, orig_name):
    new_name = orig_name[orig_name.find('.')+1:]
    order_column_name = f'{new_name}Order'
    params_column_name = f'{new_name}Params'
    df[order_column_name]=df['expanded_trans_seq'].apply(lambda x: [n for n, l in enumerate(x) if l.startswith(orig_name) ])
    df[order_column_name] = df[order_column_name].apply(lambda x : x[0]+1 if x else 0)
    df[params_column_name]=df['expanded_trans_seq'].apply(lambda x: [l[l.find('(')+1:l.rfind(')')] for l in x if l.startswith(orig_name) ])
    df[params_column_name]=df[params_column_name].apply(lambda x: x[0] if x else None)
    return [order_column_name, params_column_name]

def regenerate(session, x, topdir, variant_id):
    for se, lfname in x:
        envdict = saveenvvars(se, lfname)['envdict']
        searchdir=os.path.join(topdir, f'se-{se.id}')
        os.makedirs(searchdir)
        for sf in se.srcfiles:
            print(sf.data, file=open(os.path.join(searchdir, sf.srcfilename), 'w'))
        all_orig_srcfilenames=[os.path.join(searchdir, sf.srcfilename) for sf in se.srcfiles]
        for v in se.variants:
            if v.id == variant_id: 
                workdir=os.path.join(searchdir, f'v-{v.id}')
                os.makedirs(workdir)
                # Copy in original source code to be regenerated as transformed code (done by Locus inplace generation)
                for osf in all_orig_srcfilenames:
                    shutil.copy2(osf, workdir)
                all_srcfilenames=[os.path.join(workdir,sf.srcfilename) for sf in se.srcfiles]

                locus_out_file = regenerate_locus_file(session, envdict, v, workdir)
                ice_inst = regenerate_source_file(all_srcfilenames, locus_out_file, False)
                print(f'Output source files at {workdir}')
    print('Finished file generation.')

def summarize_db(session, x, topdir, time_str):
    start_time = datetime.datetime.now()
    summary_df = pd.DataFrame()
    for se, lfname in x:
        if len(se.srcfiles) == 0:
            print('emtpy srcfiles continue...')
            continue
        envdict = saveenvvars(se, lfname)['envdict']
        searchdir=os.path.join(topdir, f'se-{se.id}')
        # LORE codelet should process 1 file at a time
        #assert len(se.srcfiles) == 1
        if len(se.srcfiles) == 1:
            codelet_name = re.sub('_loop\.c.*$','',se.srcfiles[0].srcfilename)
        else:
            codelet_name = ",".join([s.srcfilename for s in se.srcfiles])
        #os.makedirs(searchdir)
        #for sf in se.srcfiles:
        #    print(sf.data, file=open(os.path.join(searchdir, sf.srcfilename), 'w'))
        # all_srcfilenames=[os.path.join(searchdir,sf.srcfilename) for sf in se.srcfiles]
        orig_unit, orig_medmetric = get_metric(se.original_variant)
        for v in se.variants:
            workdir=os.path.join(searchdir, f'v-{v.id}')
            os.makedirs(workdir)
            # Will be list of list - each list correspond to 1 experiment which itself contains mutiple values
            unit, medmetric = get_metric(v)
            #locus_out_file = regenerate_locus_file(session, envdict, v, workdir)
            assert orig_unit == unit
            speedup = orig_medmetric / medmetric

            #ice_inst = regenerate_source_file(all_srcfilenames, locus_out_file, True)
            # Transformation info in ice_inst.transformation_dict
            summary_df = pd.concat([summary_df, 
                pd.DataFrame([[se.id, codelet_name, v.id, medmetric, speedup, v.configuration.transformation.data]], columns=['search id', 'codelet', 'variant id', unit, 'speedup', 'transformation seq'])], ignore_index=True)

    summary_df = summary_df.sort_values(by=[unit])
    outcsv = os.path.join(topdir, f'summary-{time_str}.csv')
    summary_df.to_csv(outcsv, index=False)
    end_time = datetime.datetime.now()
    print(f'Summarization done in {end_time-start_time} ({start_time} - {end_time})')
    print(f'Output CSV saved at {outcsv}')

def get_metric(v):
    expvalues = [e.expvalues for e in v.experiments]
    units = [m.unit for l in expvalues for m in l]
            # Make sure unit is the same
    assert len(set(units)) == 1
    unit = units[0]
    emetrics = [m.metric for l in expvalues for m in l]
    medmetric = stat.median(emetrics)
    return unit,medmetric

def regenerate_source_file(all_srcfilenames, locus_out_file, dry_run):
    argparser = argparse.ArgumentParser(add_help=True, 
                formatter_class=argparse.ArgumentDefaultsHelpFormatter, 
                parents=[iceargparser, optlangargparser])
            #srcfile='/host/nfs/site/proj/alac/data/UIUC-LORE/codelets/tmp/lore-codelets/full_src/all/NPB_2.3-OpenACC-C/BT/bt.c_compute_rhs_line1907_0/bt.c_compute_rhs_line1907_loop.c.0.c.iceorig.c'
            # TODO: Check with Thiago: may want to add an option to have no output at all
    output_mode = ICE_OUTPUT_MODE_STDOUT if dry_run else ICE_OUTPUT_MODE_INPLACE
    args = argparser.parse_args(['--output', output_mode, '--srcfiles', *all_srcfilenames, '--optfile', locus_out_file]) 
    args.rundirpath = iceinit_logging()
            # Have to save the locustree and use the saved optfile as ICE.run() tries to copy optfile
    lp = LocusParser(args.optfile, args.debug)
    ice_inst = ICE(lp, None, args)
    ice_inst.run()
    return ice_inst

def regenerate_locus_file(session, envdict, v, workdir):
    conf_results=session.query(m.LocusFile).join(m.Configuration).filter(m.Configuration.id == v.configurationid)
    assert conf_results.count() == 1
            # Getting the only locus file
    lprog = conf_results.first()
    lparser = LocusParser()
    locustree = lparser.parse(lprog.data, False)
    searchnodes = {}
    replEnvVars(locustree, envdict)
    fakeparser = argparse.ArgumentParser()
    fakeparser.add_argument('--debug', required=False, action='store_true', default=False)
    fakeargs = fakeparser.parse_args([])
    searchbase.applyDFAOpts(locustree, fakeargs)
    searchbase.buildSearchNodes(locustree.topblk, searchnodes)
    for name, ent in locustree.items():
        searchbase.buildSearchNodes(ent, searchnodes)
    revertse = {}
    searchbase.convertDesiredResult(searchnodes, v.configuration.data, revertse)
            #locus_out_file='/tmp/out.scop.locus'
    locus_out_file=os.path.join(workdir, lprog.locusfilename)
    GenLocus.searchmode(locustree, locus_out_file)
    return locus_out_file

if __name__ == "__main__": 
    main()
