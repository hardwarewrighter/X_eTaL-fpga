# Handoff: the activation unit on the Tang Nano 9K

From the Mac lane to the Linux (board) lane, 2026-10-27: demo 1 of
[activation-gating.md](activation-gating.md). What is ready on `main`,
the board top and serial protocol to build around it, and what the
board must show. Board files (`boards/`, `scripts/board-*.py`, their
recipes) stay the Linux lane's; the Mac lane does not edit them.

## What is ready

| What | Where | State |
| ---- | ----- | ----- |
| The specification | `libs/Act` (`ac:`), [its reference](../libs/Act/docs/README.md) | 12 function codes at 8 bits; 13 checks on every input and code; doc tests |
| The unit as a circuit | `libs/Act/rtl/act-unit.v`, module `act_unit` | checked clock for clock against X_eTaL over 3585 queries by the IR interpreter, the netlist simulator and iverilog; Verilator and Yosys clean |
| Its size | `just fit act-unit` | 140 LUTs, 20 flip-flops, 34 ALUs, 1 block RAM, 1 multiplier (Yosys's Gowin synthesis; the 9K has 8640, 6480, 26 and 20) |
| The expected answers | `libs/Act/tests/demo-act-unit.out` | lines 1 to 3: the queries (f, x, g); line 4: the answers, after reset and after every clock |

Pull `main`, run `just gate`, then `just fit act-unit`.

## The unit's ports

| Port | Width | Meaning |
| ---- | ----- | ------- |
| `clk` | 1 | any clock; 27 MHz directly (no divider needed) |
| `rst` | 1 | synchronous, high; hold it for at least one clock |
| `in_f` | 8 | the function code; only its low four bits are used |
| `in_x` | 8 | the input (two's complement, Q4.4: `x / 16`), the GLU's value |
| `in_g` | 8 | the GLU's gate (Q4.4); ignored by the other codes |
| `out_y` | 8 | the answer (two's complement; Q4.4 or Q1.6 by code) |

One query a clock; the answer to the query presented at a clock edge
is on `out_y` after the second edge that follows (two registers: the
ROM read, then the output). The ROM is a registered read, so Yosys
maps it to one block RAM; at reset it reads word 0, which holds 0.
The codes:

| Code | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12-15 |
| ---- | - | - | - | - | - | - | - | - | - | - | -- | -- | ----- |
| Function | identity | ReLU | leaky ReLU | ReLU6 | hard-tanh | hard-sigmoid | sigmoid | tanh | SiLU | GELU | exp | GLU | 0 |

## The board top (the Linux lane's, to write)

`boards/tangnano9k/act-top.v`, on the calculator's pins (`uart.cst`:
the clock 52, reset button 3, UART receive 18 and transmit 17; the LED
10 added as `scripts/board-hex1000.py` adds it), so `board.json` needs
no change. The UART: the emitted core the
calculator top already uses (`boards/examples/uart.xir`, 234 clocks a
bit at 115200 baud).

**Protocol** (raw bytes, no text):

- The laptop sends a query as three bytes: `f`, `x`, `g`.
- The board answers each query with one byte, `y`.
- A gap of 1 ms or more on the receive line (27000 clocks) resets the
  byte count, so a partial query left by an interrupted run never
  shifts the next one. The laptop writes each query's three bytes
  together (a whole sweep in one write is fine: the board sends one
  byte for every three it receives, so the transmitter never falls
  behind).

The top: a byte counter; on the third byte, present `f`, `x`, `g` to
the unit for one clock, take `out_y` two clocks later, and send it.
The LED as on the calculator (a heartbeat, or a toggle per query).

## What the board must show

The sweep: the 3584 queries of `demo-act-unit.out` (the items of
lines 1 to 3, without the last, which is the empty query that lets
the circuit's last answer out). The answers must equal items 3 to 3586
of line 4 (the first two are the output register after reset and
after the first clock), byte for byte, in order:

| Queries | What |
| ------- | ---- |
| 1 to 3072 | codes 0 to 11, each over x = -128 to 127 (g = x) |
| 3073 to 3328 | the GLU, every gate g, a scrambled value |
| 3329 to 3584 | every 8-bit code (x as its own code; codes read modulo 16) |

At 115200 baud the sweep is 10752 bytes out and 3584 back, about one
second. One mismatch means the board does not agree with the
evaluator; report the first few (query, expected, got). Record the
resources and the timing (nextpnr's maximum clock) as for the
calculator, and distinguish simulation evidence from the board's.

Suggested, in the board lane's way: `scripts/board-act.py` with
recipes `board-act-check` (the top under iverilog with a bit-level
UART testbench running a part of the sweep), `board-act-build`,
`board-act-flash` (SRAM by default), `board-act-sweep` (the comparison
above) and, as a second part, `board-act-plot`: each function's 256
answers against the float function (`ac:f_sigmoid` and the others; a
CSV for any plotting tool), the quantization error visible.

## Next on the Mac lane

The neuron (`libs/Neuron`: `y = act(W x + b)` at 8 bits with a 32-bit
accumulator and requantization), then lanes and weight banks (demo 2)
and the SD card path, in the order of
[activation-gating.md](activation-gating.md).
