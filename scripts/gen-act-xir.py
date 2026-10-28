#!/usr/bin/env python3
"""The activation unit hand-lowered to the provisional IR: writes
libs/Act/demos/act-unit.xir, the circuit of ac:a_ct as the demo
libs/Act/demos/act-unit.xtl runs it, one query a clock, the answer two
clocks later:

  clock 1: the ROM word at ac:a_ddress f x g is read into t (a
           registered read: one block RAM), and the code (f's low four
           bits) and x are registered beside it;
  clock 2: y is the answer for the registered code: x, the logic
           functions of x (ReLU, leaky ReLU, ReLU6, hard-tanh,
           hard-sigmoid), the ROM word (codes 6 to 10), the GLU
           (x * t + 32) >> 6 (code 11), else 0.

The ROM is ac:Tables, lines 1-5 of the baseline demo-tables.out; the
streams f, x and g are lines 1-3 of demo-act-unit.out; y must reproduce
line 4, after reset and every clock (scripts/check-equiv.sh).

  scripts/gen-act-xir.py [--check]   (--check: fail if the pinned .xir
                                      differs)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "libs/Act/demos/act-unit.xir"
UNIT = ROOT / "libs/Act/tests/demo-act-unit.out"
TABLES = ROOT / "libs/Act/tests/demo-tables.out"


def words(line):
    return [int(w) for w in line.split()]


def program():
    unit = UNIT.read_text().splitlines()
    f, x, g = (words(unit[i]) for i in range(3))
    rom = [w for line in TABLES.read_text().splitlines()[:5] for w in words(line)]
    assert len(rom) == 1280 and len(f) == len(x) == len(g)
    bases = [0] * 16
    for c in range(6, 11):
        bases[c] = 256 * (c - 6)
    j = lambda v: " ".join(str(w) for w in v)
    return f"""# The activation unit, the circuit of ac:a_ct (libs/Act), one query a
# clock, the answer two clocks later: the ROM word read into t (block
# RAM), the code and x registered beside it; then y from them.
# Written by scripts/gen-act-xir.py; do not edit (regenerate).
# baseline: demo-act-unit 4
%f = stream i8 {j(f)}
%x = stream i8 {j(x)}
%g = stream i8 {j(g)}
%rom = const i8[1280] {j(rom)}
%bases = const i16[16] {j(bases)}
%t = state i8 0
%c = state i8 0
%xr = state i8 0
%y = state i8 0
# Clock 1: the address (ac:a_ddress), the ROM read, the code and x.
%k15 = const i8 15
%k11 = const i8 11
%k128 = const i16 128
%fc = map and %f %k15
%isglu = map eq %fc %k11
%ix8 = select %isglu %g %x
%ix16 = cast i16 %ix8
%ix = map add %ix16 %k128
%base = lookup %bases %fc
%addr = map add %base %ix
%word = lookup %rom %addr
# Clock 2: the answer for the registered code.
%zero = const i8 0
%k16 = const i8 16
%km16 = const i8 -16
%k32 = const i8 32
%km32 = const i8 -32
%k96 = const i8 96
%k0 = const i8 0
%k1 = const i8 1
%k2 = const i8 2
%k3 = const i8 3
%k4 = const i8 4
%k5 = const i8 5
%k6 = const i8 6
%k10 = const i8 10
%relu = map max %xr %zero
%neg = map lt %xr %zero
%xr8 = shr %xr 3
%leaky = select %neg %xr8 %xr
%relu6 = map min %relu %k96
%ht1 = map max %xr %km16
%ht2 = map min %ht1 %k16
%htanh = shl %ht2 2
%hs1 = map max %xr %km32
%hs2 = map min %hs1 %k32
%hsig = map add %hs2 %k32
%x16 = cast i16 %xr
%t16 = cast i16 %t
%k32w = const i16 32
%p = map mul %x16 %t16
%pr = map add %p %k32w
%ps = shr %pr 6
%glu = cast i8 %ps
%ge6 = map ge %c %k6
%le10 = map le %c %k10
%istab = map and %ge6 %le10
%is0 = map eq %c %k0
%is1 = map eq %c %k1
%is2 = map eq %c %k2
%is3 = map eq %c %k3
%is4 = map eq %c %k4
%is5 = map eq %c %k5
%is11 = map eq %c %k11
%s11 = select %is11 %glu %zero
%stab = select %istab %t %s11
%s5 = select %is5 %hsig %stab
%s4 = select %is4 %htanh %s5
%s3 = select %is3 %relu6 %s4
%s2 = select %is2 %leaky %s3
%s1 = select %is1 %relu %s2
%s0 = select %is0 %xr %s1
next %t %word
next %c %fc
next %xr %x
next %y %s0
trace %y
"""


def main():
    text = program()
    if "--check" in sys.argv[1:]:
        if not OUT.exists() or OUT.read_text() != text:
            print(f"FAIL: {OUT.relative_to(ROOT)} is stale (scripts/gen-act-xir.py)")
            sys.exit(1)
        print(f"gen-act-xir: {OUT.relative_to(ROOT)} is current")
        return
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
