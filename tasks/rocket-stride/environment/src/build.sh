#!/bin/bash
# Linux amd64. Build the CPU once; subsequent policy changes replace only a truth table.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
[[ $(uname -sm) == 'Linux x86_64' ]] || { echo 'Expected Linux amd64' >&2; exit 1; }
mkdir -p "${1:?usage: build.sh BUILD_DIR}"
cd "$1"
fetch() {
    if [[ ! -f $2 ]]; then
        curl -fsSL --retry 3 --max-time 180 "$1" -o "$2.part"
        mv "$2.part" "$2"
    fi
    echo "$3  $2" | sha256sum -c -
}

revision=d641037640637471e82646e69a055475cd2abfab
rtl="https://raw.githubusercontent.com/litex-hub/pythondata-cpu-rocket/$revision/pythondata_cpu_rocket/verilog"
config="$rtl/generated-src/freechips.rocketchip.system.LitexConfig_linux_4_1"
fetch "$config.v" System.v 08f70b936364b86c929d6064b5919d6bfd49ba1e3d6262d9c7156742b7167742
fetch "$config.behav_srams.v" srams.v 6276f1989890a99a27941aaef5aa07d33ce52447dba1dae7f91aa80bb8cfcfb2
fetch "$rtl/vsrc/AsyncResetReg.v" AsyncResetReg.v 96700ec42cd45d2933942aa138d76a4e2352c853b7045cb5b7625043aa58652e
fetch "$rtl/vsrc/EICG_wrapper.v" EICG_wrapper.v 8532a50a212f146f10208717be24168a2de73a9754786da272d0dbfcd556c307
fetch "$rtl/vsrc/plusarg_reader.v" plusarg_reader.v 482a63c1f24a7ac920909620bd0df108e6954eabf9520de6e72334a2b5450efb

wheel=https://files.pythonhosted.org/packages/4f/46/b5b817e9652f8179cef831b37a150866e9cbbb5bcad3d5d6fe86281bd3fd/verilator-5.54.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
fetch "$wheel" verilator.whl 10b031668dd82c879c1bed9848d8e46ef836b7410a091faec0692edb7461d693
python3 -m zipfile -e verilator.whl tools
export VERILATOR_ROOT="$PWD/tools/verilator"
chmod +x "$VERILATOR_ROOT"/bin/*
export PATH="$VERILATOR_ROOT/bin:$PATH"
verilator --cc --top-module ExampleRocketSystem --prefix VSoC --Mdir "$PWD/obj" \
    --output-split 12000 -Wno-fatal --x-initial 0 --x-assign 0 -DSYNTHESIS -CFLAGS '-std=c++20' \
    System.v srams.v AsyncResetReg.v EICG_wrapper.v plusarg_reader.v --exe "$src/bank.cc"
make -s -C obj -j"${JOBS:-2}" -f VSoC.mk OPT_FAST=-O2 OPT_SLOW=-O0 PYTHON3=python3
install -m755 obj/VSoC system
