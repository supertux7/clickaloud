#!/bin/bash
# Builds ClickaloudSetup.exe on Linux. Needs nsis and gcc-mingw-w64.
set -e
cd "$(dirname "$0")"
rm -rf stage && mkdir stage
cp -r ../app/. stage/ && cp README.txt ../LICENSE stage/
rm -rf stage/__pycache__ stage/config.json stage/learned.json
x86_64-w64-mingw32-windres launcher.rc -O coff -o launcher.res
x86_64-w64-mingw32-gcc -O2 -s -municode -mwindows -static launcher.c launcher.res -lshell32 -o stage/Clickaloud.exe
rm launcher.res
makensis -V2 -DOUT="${1:-$PWD/../ClickaloudSetup.exe}" setup.nsi
rm -rf stage
