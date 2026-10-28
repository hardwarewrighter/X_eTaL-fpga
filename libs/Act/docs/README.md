# Act

8-bit activation and gating functions, the arithmetic of an activation
unit (demo 1 of [activation-gating.md](../../../docs/activation-gating.md)).

```
"ac:" u_se< "Act"
```

Put each library's `src/` directory on `XETAL_PATH` (`just path`
prints them; see the [README](../../../README.md)); `ac:` is the
recommended alias.

## Numbers

Every input is an 8-bit Int in Q4.4: `q` stands for `q / 16`, -8 to
7.9375. Every result is an 8-bit Int, in Q4.4 for the unbounded
functions and in Q1.6 (`q / 64`, 1.0 is 64) for those bounded by 1:

| Code | Name | Function | Out | How |
| ---- | ---- | -------- | --- | --- |
| 0 | identity | `x` | Q4.4 | wiring |
| 1 | relu | `max(x, 0)` | Q4.4 | a compare |
| 2 | leaky | `x`, or `x / 8` rounded down below 0 | Q4.4 | a shift |
| 3 | relu6 | `x` clamped to 0 to 6 | Q4.4 | two compares |
| 4 | hardtanh | `x` clamped to -1 to 1 | Q1.6 | two compares, a shift |
| 5 | hardsigmoid | `x / 4 + 1/2` clamped to 0 to 1 | Q1.6 | two compares, an add |
| 6 | sigmoid | `1 / (1 + e^-x)` | Q1.6 | table |
| 7 | tanh | `tanh x` | Q1.6 | table |
| 8 | silu | `x sigmoid(x)` | Q4.4 | table |
| 9 | gelu | GELU, tanh form | Q4.4 | table |
| 10 | exp | `e^x`, saturated above 0.69 | Q1.6 | table |
| 11 | glu | `v sigmoid(g)`, `v` the input `x` | Q4.4 | the sigmoid table, a multiply |
| 12-15 | | 0 | | |

A code is read modulo 16. A table is the float function at the 256
inputs, scaled, rounded once (half up) and saturated to 8 bits: exact
for 8-bit inputs by construction, at most half a step from the float
function (demo `tables`). The GLU's product is rounded half up back to
Q4.4: `(v * s + 32) / 64` rounded down. The float sigmoid, tanh and
GELU are defined here from `e_xp` until a pinned library has them (ask
F15 in [xetal-asks.md](../../../docs/xetal-asks.md)).

## Functions

| Function | Type | What |
| -------- | ---- | ---- |
| `ac:r_ound y` | `Float -> Int` | the nearest Int, a half up |
| `ac:s_at8 y` | `Num a => a -> a` | clamped to -128 to 127 |
| `ac:r_elu q` | `Int -> Int` | ReLU (code 1) |
| `ac:l_eaky q` | `Int -> Int` | leaky ReLU (code 2) |
| `ac:r_elu6 q` | `Int -> Int` | ReLU6 (code 3) |
| `ac:h_ardTanh q` | `Int -> Int` | hard-tanh (code 4) |
| `ac:h_ardSigmoid q` | `Int -> Int` | hard-sigmoid (code 5) |
| `ac:f_sigmoid x` | `Num a => a -> Float` | the float sigmoid the table comes from |
| `ac:f_tanh x` | `Num a => a -> Float` | the float tanh |
| `ac:f_gelu x` | `Float -> Float` | the float GELU, tanh form |
| `ac:s_igmoid q` | `Int -> Int` | sigmoid (code 6, table 0) |
| `ac:t_anh q` | `Int -> Int` | tanh (code 7, table 1) |
| `ac:s_ilu q` | `Int -> Int` | SiLU (code 8, table 2) |
| `ac:g_elu q` | `Int -> Int` | GELU (code 9, table 3) |
| `ac:e_xp8 q` | `Int -> Int` | exp (code 10, table 4) |
| `ac:Inputs` | `Int` | -128 to 127, table order |
| `ac:Tables` | `Int` | the five tables, 1280 words: the unit's ROM |
| `v ac:g_lu g` | `Int -> Int -> Int` | the GLU gate (code 11) |
| `ac:Codes` | text | the codes' names |
| `f ac:a_ct x g` | `Int -> Int -> Int -> Int` | the unit's answer for code `f` (curried: `u:a_ct := ac:a_ct f`, then `x u:a_ct g`) |
| `f ac:a_ddress x g` | `Int -> Int -> Int -> Int` | the ROM address the circuit reads |

## The circuit

`demos/act-unit.xir` (written by `scripts/gen-act-xir.py` from the
baselines) is `ac:a_ct` as a clocked circuit, one query a clock, the
answer two clocks later:

1. The ROM word at `ac:a_ddress f x g` is read into a register (a
   registered read: one block RAM), and the code and `x` are
   registered beside it.
2. The output register takes the answer for the registered code.

The query stream of `demos/act-unit.xtl` sweeps every input through
every code, the GLU with every gate, and every 8-bit code; the IR
interpreter, the netlist simulator and the Verilog under iverilog give
the evaluator's 3586 outputs exactly (`just equiv`, `just rtl`).
`just fit act-unit`: 140 LUTs, 20 flip-flops, 34 ALUs, 1 block RAM and
1 multiplier (Yosys's Gowin synthesis). The board top and its serial
protocol for the Tang Nano 9K are in
[handoff-act-9k.md](../../../docs/handoff-act-9k.md).

## Examples

From `../tests/basics.xtl`, each code at -8, -4, -2, -1, 0, 1, 2, 4 and
7.9375 (codes 0 to 11, then 12 to 15, then 16, 17 and -1):

```
-128 -64 -32 -16  0  16  32  64 127
   0   0   0   0  0  16  32  64 127
 -16  -8  -4  -2  0  16  32  64 127
   0   0   0   0  0  16  32  64  96
 -64 -64 -64 -64  0  64  64  64  64
   0   0   0  16 32  48  64  64  64
   0   1   8  17 32  47  56  63  64
 -64 -64 -62 -49  0  49  62  64  64
   0  -1  -4  -4  0  12  28  63 127
   0   0  -1  -3  0  13  31  64 127
   0   1   9  24 64 127 127 127 127
   0  -1  -4  -4  0  12  28  63 127
```

## Demos

- [`demos/tables.xtl`](../demos/tables.xtl): the five tables and their
  largest distance from the float functions.
- [`demos/act-unit.xtl`](../demos/act-unit.xtl): the unit as the
  circuit runs it; its baseline is the circuit's specification.

## Provenance

Written for X_eTaL-fpga.
