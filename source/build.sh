#!/bin/bash
# Builds PHOTOSIM.MO inside a Magic Lantern source tree. Usage: build.sh <ml-tree>
set -e
here=$(cd "$(dirname "$0")" && pwd); ml=${1:?path to the Magic Lantern tree}
mkdir -p "$ml/modules/photosim"
cp "$here"/photosim/{photosim.c,layout.h,Makefile,README.rst} "$ml/modules/photosim/"
make -C "$ml/modules/photosim"
