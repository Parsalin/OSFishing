#!/bin/bash
# build.sh <scene>...   builds the named scenes (needs _assets: python fetch_assets.py _assets)
cd "$(dirname "$0")"; A="$PWD/_assets"; A="$(cygpath -m "$A")"
for s in "$@"; do "/c/Program Files/Blender Foundation/Blender 4.0/blender.exe" -b -P scenes.py -- "$A" $s 2>&1 | grep -E "^SCENE|Error|error|Traceback|File \"|^    [a-z]" ; done
