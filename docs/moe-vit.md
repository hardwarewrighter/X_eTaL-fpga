# A mixture-of-experts vision transformer on the Tang boards

The FPGA half of a small UbiMoE (arXiv 2502.05602, Dong et al., ISCAS
2025: an FPGA accelerator for vision transformers with
mixture-of-experts layers). A design note (2026-12-02), planned as
Saga 7 in [plan.md](plan.md). Numbers marked "estimate" are
arithmetic, not measurements; "to verify" has not been checked with
the tools.

The work is split between two repositories:

- **X_eTaL-ML** (another agent, `../../softwarewrighter/X_eTaL-ML`):
  the model in X_eTaL, trained, its 8-bit version (the bit-exact
  reference), the streaming attention and the round-robin dispatch as
  checked functions, and the cost model and its search.
- **This repository:** the kernels as circuits, checked against that
  reference clock for clock, their measured cost fed back to the cost
  model, and the model on the boards.

This repository changes only itself; what it needs from X_eTaL-ML is
listed below (The interface) and asked for there, never done here.

## What the paper does, and what we keep

UbiMoE has three ideas. All three are kept at small scale; its
benchmark numbers (Xilinx ZCU102 and Alveo U280, about 100 times a
Tang board) are not a goal.

1. **Streaming fused attention.** Each processing element (PE) holds
   one query; the keys and values are broadcast to every PE. Each PE
   keeps its row's running maximum, sum and output, and divides once
   at the end; the score matrix is never stored. A correct one-pass
   form rescales the sum and the output by `exp(old max - new max)`
   when the maximum grows (as FlashAttention does). We build that
   form.
2. **A reusable linear kernel for the experts.** A round-robin router
   is the only reader of the input: it deals the tokens routed to the
   current expert to N_L compute units in turn, so their loads differ
   by at most one, and the expert's weights are broadcast, read once.
3. **A cost model and a search.** Formulas predict each kernel's
   multipliers, block RAM and latency; a search sizes the experts'
   kernel to the smallest that keeps pace with attention, and the two
   overlap through double buffers. Here the prediction is checked
   against what Yosys, nextpnr and the netlist simulator report: the
   demo's real result.

## The model (X_eTaL-ML's to fix; the sizes assumed here)

An 8 x 8 digit image in 16 patches of 2 x 2, embedding width 16, one
transformer layer with 2 heads (head width 8), a mixture-of-experts
feed-forward of 4 experts (16 to 32 to 16), a top-1 or top-2 gate,
mean pooling, 10 classes. 8-bit weights and activations, 32-bit
accumulators, requantization by a scale and a shift (Saga 5's format).

| Part | Weights (estimate) | MACs per image (estimate) |
| ---- | ------------------ | ------------------------- |
| patch embedding, 4 to 16, and positions | 64 + 256 | 1,024 |
| Q, K, V, 16 to 48 | 768 | 12,288 |
| scores and the weighted values, 2 heads | none | 8,192 |
| output projection, 16 to 16 | 256 | 4,096 |
| gate, 16 to 4 | 64 | 1,024 |
| experts, 4 x (16 to 32 to 16) | 4,096 | 32,768 at top-2 (16,384 at top-1) |
| classifier, 16 to 10 | 160 | 160 |
| **all** | **about 5.7 K, 6 KB with the biases** | **about 60 K at top-2** |

**The whole model fits the Tang Nano 9K's block RAM** (26 blocks of
2 KB): the weights need 3 or 4 blocks. So the 9K, already verified
over its USB serial port, runs the whole model first. The Primer 20K
(or the Nano 20K, the same GW2A-18 die) is for the scale-up the cost
model chooses: more lanes, a larger model, the camera path of
[activation-gating.md](activation-gating.md).

## The kernels

Each kernel is an X_eTaL function first (X_eTaL-ML's, or a library
here for what is only schedule), then a hand-lowered `.xir` twin, the
Verilog, and `just fit`, as for every circuit here (plan A2).

| Kernel | What it is | Built from |
| ------ | ---------- | ---------- |
| **Linear kernel** | N_L multiply-accumulate units; the weights broadcast from one block RAM bank a clock; the tokens dealt by the router; 32-bit accumulators, requantization, an optional activation | Saga 5's `matvec` lanes; `libs/Act` for the activation |
| **Round-robin router** | from the gate's top-k: each expert's token list, then the tokens dealt to the units in turn | the gate is a linear kernel plus a top-k compare; the dispatch is X_eTaL-ML's function, lowered |
| **Attention PE** | a query in registers; keys and values streamed; the running max, sum and output; `exp(score - max)` and the rescale `exp(old - new)` as table reads; one division per row at the end | a 16-bit exp table for inputs at or below 0 (one block RAM); a sequential divider |
| **Double buffers** | ping-pong buffers between attention and the experts, so token block k's experts run while block k+1's attention does | block RAM pairs, a controller |
| **Controller** | the layer order, the expert loop, the buffers' swaps, a cycle counter | a clocked program |

What each costs on the 9K (estimates, for the cost model to replace):
an 8-bit MAC unit is one 18 x 18 multiplier (20 on the 9K; Apicula's
DSP support to verify) or 60 to 80 LUTs; the exp and reciprocal
tables are a block RAM each; at 8 linear units and 8 attention PEs a
top-2 image is about 8,000 clocks, 0.3 ms at 27 MHz. Sending the 64
pixels at 115,200 baud takes 5.6 ms, so on the serial path the
measured result is clocks per image, not images per second; a test
set's throughput goes through the SD card path (demo 2 of
activation-gating.md).

## The interface with X_eTaL-ML

What this repository needs from X_eTaL-ML, to file there (it does not
change X_eTaL-ML):

1. **An 8-bit model whose every operation is exactly specified in
   integers**: each scale and shift, each rounding (half up, as
   `libs/Act`), saturation, the tables (exp, reciprocal), the top-k's
   tie-break (the lower expert number first is assumed), the order of
   the accumulation where it matters (it does not, for wrapping sums
   within 32 bits).
2. **The one-pass attention as the reference.** In integers the
   one-pass form (rescaling as the max grows) and the two-pass form
   (max first, then exp and sum) round differently, so they are
   different functions. The reference must be the one the hardware
   computes: the one-pass form, with its rescale and its final
   division defined in integers, checked against float softmax within
   a stated tolerance.
3. **No LayerNorm in the 8-bit model**, or a hardware form of it
   (RMSNorm with a table of reciprocal square roots, one per token): a
   per-token mean, variance and square root are a divider and a
   square root per token, which the small boards can afford only as
   tables and sequential units.
4. **Pinned outputs**: the weights and scales as data (a text file of
   Ints, or an X_eTaL value this repository reads at the pin), test
   images with their logits, and the intermediate values at each stage
   (the embedding, each head's output, the gate's choices and the
   dispatch, each expert's output) so each kernel is checked alone
   before the whole.
5. **The cost model's inputs**: the formulas take Gowin resources (18
   x 18 multipliers, 18 Kbit block RAMs, LUT4s) and this repository's
   measured per-kernel costs (below).

**Answered (2026-12-03).** X_eTaL-ML's `docs/moe-vit-plan.md`
(commit 921824b, its Saga 9, moe-vit, proposed after its Saga 8)
plans all five, and further asks go to its `docs/fpga-asks.md`:

| # | Their answer | Their step | Waited on here by |
| - | ------------ | ---------- | ----------------- |
| 1 | a library `libs/Int8`: `r_equant (m, s) acc` = `sat8((acc * m + 2^(s-1)) >> s)`, `s_at`, `w_rap32`, `t_opk` (ties to the lower expert number) | 3 int-lib | 2 linear-kernel, 3 gate-router (the format) |
| 2 | `o_nline`, the integer one-pass attention, as the reference; `t_woPass` kept only to show they differ; an exp table `exp(d / 2^f)` for d in -255..0, 16-bit, 2^15 at 0; one division per output, rounding half up | 2 online-softmax, 3 int-lib | 5 attn-pe |
| 3 | trained without a norm first; RMSNorm with a 256-entry reciprocal-square-root table only if accuracy needs it | 5 moe-vit-train | 6 moe-model |
| 4 | `demos/moe-vit/data/int8/`: Int text files, one per array and per stage (the embedding, each head, the gate's scores and choices, the dispatch, each expert, the logits), with a README | 6 moe-vit | 4 ml-pin |
| 5 | `cost.xtl` in Gowin terms (20 and 48 multipliers, 26 and 46 block RAMs, LUT4s), an exhaustive search and the paper's binary search; predicted against this repository's measured table | 7 cost-model, 8 cost-measured | they wait on 7 cost-table |

Their model keeps the sizes above: MNIST's center 24 x 24 averaged in
3 x 3 blocks to 8 x 8, ReLU experts, a load-balancing loss. Their
fallback, if 2 x 2 patches of 8 x 8 train poorly, is 4 x 4 patches of
a 16 x 16 image; the estimates here then change with it.

Points to settle with them (step 1, moe-asks, filed in their
`docs/fpga-asks.md`):

- **The requantization product's width.** `acc * m` with a 32-bit
  `acc` overflows 32 bits unless `m` is bounded; the circuit needs the
  bound on `m` (or a stated product width, such as 48 bits) and
  whether the product wraps or is checked to stay in range.
- **The exp table's clamp.** A score difference below -255 (scores
  wider than 8 bits, which their own to-verify names): the table's
  last word or 0, and `f`, the fraction bits of d.
- **Rounding half up for negative quotients.** The weighted values are
  signed, so the final division's rule needs stating for a negative
  numerator: half toward plus infinity, `floor((2n + d) / (2d))`, is
  assumed, as `libs/Act`.
- **The rescale's shift and width.** The sum and the output multiplied
  by a 16-bit table word and shifted back: the shift (15 is assumed),
  its rounding, and the widths of the running sum and output.

This repository pins X_eTaL-ML as it pins X_eTaL-libraries (an
`XETAL_ML_COMMIT`, `just ml-pin`, the library on `XETAL_PATH`), moved
only between steps.

What this repository gives back: a table per kernel and lane count of
LUTs, flip-flops, block RAMs and multipliers (`just fit`, then
nextpnr's placement), clocks per image (the netlist simulator), and
the maximum clock (nextpnr), for the cost model to be checked against.

## Missing from the IR (this repository's own work)

- `matvec` and the lanes for it (Saga 5, step 2).
- Integer division: a sequential divider as a clocked twin (a
  subtraction and a shift a clock), rather than a `div` operation.
- Top-k with indices (a compare tree giving the expert numbers).
- Several block RAM banks read in one clock (per expert, per buffer):
  `--memories` today makes one memory per state vector; more than one
  is to check.

None needs an X_eTaL change; a streaming or scan form in X_eTaL itself
would be an ask (F5's left fold) and is not required, since clocked
twins already express the running state.

## The demo

- From a clone: `just` sends a digit over the 9K's serial port and
  prints the board's logits, its experts' choices and its clock count
  beside the evaluator's: identical.
- The cost model's predicted clocks and resources beside the measured
  ones, per kernel and for the whole model, on the 9K and later the
  20K.
- X_eTaL-ML's live page (draw a digit, its patches, the attention
  map, each patch's expert, each unit's busy clocks) is X_eTaL-ML's;
  this repository supplies the measured timeline from the simulated
  circuit.

## Order

1. Saga 5 first: the neuron and `matvec` (the linear kernel's core).
   It does not wait for X_eTaL-ML.
2. The linear kernel with the router, on random weights against its
   own X_eTaL specification, while X_eTaL-ML trains the model.
3. The attention PE, once X_eTaL-ML has fixed the one-pass integer
   form.
4. The whole model in simulation against X_eTaL-ML's pinned outputs;
   the cost table.
5. The 9K (the board lane), then the 20K.

## To verify

- Apicula's support of the GW1N-9's multipliers (DSP blocks) through
  nextpnr; without it every multiplier is LUTs (8 units of 60 to 80
  LUTs still fit).
- The 9K's maximum clock for the attention PE's critical path (the
  exp read, the rescale multiply).
- The GW2A-18 boards in this repository's board flow (Apicula supports
  the family; which 20K board the user has is to record in
  [boards.md](boards.md)).
- The paper's formulas and kernel details against the PDF (this note
  works from a summary of its HTML version).
