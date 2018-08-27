#!/usr/bin/env python

import argparse
import numpy as np
import matplotlib.pyplot as plt
import tkinter

tkinter._test()

parser = argparse.ArgumentParser(description='Process some integers.')
parser.add_argument('--fileice', type=str, required=True)
parser.add_argument('--filepluto', type=str, required=True)
inputargs=parser.parse_args()

class result(object):
    def __init__(self, bench=None, loop=None, origmetric=None, plutometric=None, icemetric=None, speedupice=None, cfgexeice=None):
        self.id = None
        self.bench = bench
        self.loop = loop
        self.origmetric = origmetric
        self.plutometric = plutometric
        self.icemetric = icemetric
        self.speedupice = speedupice
        self.cfgexeice = cfgexeice

    def __str__(self):
        ret = "bench="+self.bench+" "
        ret += "loop="+self.loop+" "
        return ret

def main():
    print inputargs.fileice, inputargs.filepluto

    dictResults = {}

    #on each file expect one loop per line
    with open(inputargs.fileice, 'r') as fice:
        for line in fice:
            tupleline = (line.split())
            # Remove the beginning of the path for the benchmark
            bench=tupleline[0].split("/",4)[4]
            # Remove the end of the loop name.
            loop=tupleline[1].split("loop",1)[0]
            origmetric=tupleline[3]
            plutometric=None
            icemetric=tupleline[5]
            speedupice=tupleline[7]
            cfgexeice=tupleline[8]
            key=bench+loop
            dictResults[key] = result(bench, loop, origmetric, 
                    plutometric, icemetric, speedupice, cfgexeice)
            #print key,dictResults[key]
            print key
    #endif
    with open(inputargs.filepluto, 'r') as fpluto:
        cntFound=0
        cntNotFound=0
        for line in fpluto:
            tupleline = (line.split())
            # Remove the beginning of the path for the benchmark
            bench=tupleline[0].split("/",4)[4]
            # Remove the end of the loop name.
            loop="./"+tupleline[1].split("main",1)[0]
            keypl=bench+loop
            #print line
            print keypl
            if keypl in dictResults:
                cntFound += 1
                print "found"
            else:
                cntNotFound += 1
                print "NOT found"
        print "Found", cntFound, "NotFound", cntNotFound

    
    # Plot all the points for ICE
    y_icesorted_all = sorted(dictResults.items(), key=lambda kv:[1].speedupice)
    x_icesorted_all = xrange(len(icesorted_all))

    plt.scatter(x_icesorted_all, y_icesorted_all)
    plt.savefig("lori_ice_speedups_all.pdf")


if __name__ == "__main__":
    main()
