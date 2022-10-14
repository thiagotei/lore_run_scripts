#!/bin/bash

cd container
./build-local-image.sh
cd ..

mkdir /tmp/run
cd /tmp/run

git clone git@gitlab.com:davidwong/lore-codelets.git
cd lore-codelets
./setup.sh