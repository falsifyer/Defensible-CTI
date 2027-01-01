#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p target
rustc --edition=2021 --test main.rs -o target/tests
target/tests
rustc --edition=2021 -O main.rs -o target/experiment
target/experiment
python3 -I -B check.py
