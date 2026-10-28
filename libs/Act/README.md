# Act

8-bit activation and gating functions, the arithmetic of an activation
unit: ReLU, leaky ReLU, ReLU6, hard-tanh and hard-sigmoid as logic;
sigmoid, tanh, SiLU, GELU and exp as tables of 256 words; a GLU gate.
Its demo `act-unit` is a circuit (`rtl/act-unit.v`, module `act_unit`),
checked clock for clock against the evaluator.

```
"ac:" u_se< "Act"
```

| Directory | What |
| --------- | ---- |
| [`src/`](src/) | the library, `Act.xtl` |
| [`docs/`](docs/README.md) | the reference: every function, its type, examples, provenance |
| [`demos/`](demos/) | the tables (`tables.xtl`) and the unit as the circuit runs it (`act-unit.xtl`, its hand-lowered twin `act-unit.xir`, written by `scripts/gen-act-xir.py`) |
| [`rtl/`](rtl/) | the unit's Verilog, `act-unit.v` |
| [`tests/`](tests/) | reg-rs baselines: the test programs, the pinned export types (`types.rgt`) and the demos (`demo-*.rgt`) |

```bash
just demo-lib Act     # run its demos
just run-lib Act      # run its test programs
just test-lib Act     # check every baseline
```
