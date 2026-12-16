# WASM frame-rate spike

How fast phosphene's render loop runs in a browser, before any audio bridge
exists. `web.lg` synthesizes a 20 s track in lg, then runs listen → director →
output flat out and reports timings through `js/emit`.

    PHOS_SKIP=1 LETGO_USE_TINYGO=1 LETGO_TINYGO_OPT=2 lg -source-paths src \
      -w .out/page -w-shell spikes/wasm/shell.html spikes/wasm/web.lg
    python3 spikes/wasm/serve.py .out/page 8765        # COOP/COEP headers
    uv run --with playwright python spikes/wasm/measure.py http://127.0.0.1:8765 \
      'out=canvas&w=80&h=48&fx=plasma&frames=60'

Query: `out=canvas|ansi|none`, `w`/`h` (canvas px), `cols`/`rows`/`scale`
(ansi), `fx=plasma|milk|superscope`, `frames`, `post=0`. Natively, the same
keys are read from `PHOS_<KEY>`.

## Results, 2026-10-18

let-go `main` at b8258829 plus nooga/let-go#1076 and #1077, TinyGo 0.42.0,
headless Chromium, M-series laptop under a load average of 3–12 from other
work, so treat these as ±30%. fps is frames produced and drawn, single runs.

At the terminal's resolution (80×48 px, i.e. 160×48 cells at `--scale 2`),
canvas output:

| build                    | plasma | milk | superscope |
|--------------------------|-------:|-----:|-----------:|
| browser, VM, TinyGo      |   10.7 |  7.4 |       11.6 |

At 160×96 px (four times the pixels):

| build                          | plasma | milk | superscope |
|--------------------------------|-------:|-----:|-----------:|
| native, VM                     |   10.4 |  5.6 |       11.3 |
| native, `lg compile`           |   25.0 | 12.4 |       36.2 |
| browser, VM, stock Go          |    1.3 |    — |        1.7 |
| browser, VM, TinyGo            |    2.8 |    — |        3.4 |
| Node, `lg compile`, stock Go   |    2.1 |  1.2 |        6.5 |
| Node, `lg compile`, TinyGo     |    4.7 |  2.7 |       11.0 |

- Stock Go's WASM port runs this code 10–15× slower than native, VM or
  compiled alike; even the plain synth loop takes 13 s against 0.8 s.
  TinyGo halves that.
- Canvas beats the terminal. ANSI encoding cost 75 ms a frame at 80×48
  against 10 ms to pack RGBA (TinyGo, superscope: 7.0 fps through
  xterm.js with WebGL, against 11.6 on canvas).
- `lg compile` is 2–3× the VM natively and about 1.7× in WASM, far short of
  plain Go: most arithmetic in phosphene's kernels still goes through boxed
  `rt.*Value` calls.
- The page is 2.6 MB with TinyGo, 8.5 MB with stock Go. TinyGo's build takes
  ~100 s against ~15 s.

## let-go issues found

- **`lg compile` emits Go that doesn't type-check** (nooga/let-go#1081) for `aget`, `alength`
  and `byte-array` when the result lands in a typed local but the call goes
  through the generic `rt.Core*f` fallback: 37 sites across fft, audio,
  plasma, milk and post. Reproduces on `main` at b8258829; the commit before
  #1057 (d0108ba6) compiles cleanly. The Node numbers above wrap those call
  sites by hand.
- **`lg compile` imports namespaces it skipped** (nooga/let-go#1082). An input with "no lowerable
  defns" (the `scopes/*` presets) is still imported in `main.go`, so the build
  fails; leaving those files out of the inputs works.

## Results, 2026-12-15

Rebuilt on phosphene main `feaf7b1` (the lg compile workarounds gone, the
`#'draw` vars, the post/milk kernels) against let-go main `9a1416fc`, TinyGo
0.45.0. `web.lg` is copied to `src/phosphene/web.lg` so `lg compile` finds
it under the source root:

    export LETGO_SRC=<let-go checkout> LETGO_USE_TINYGO=1 LETGO_TINYGO_OPT=2 PHOS_SKIP=1
    lg -source-paths src -w .out/vm -w-shell spikes/wasm/shell.html src/phosphene/web.lg
    (cd src && lg compile -whole-program -w ../.out/lowered \
       -w-shell ../spikes/wasm/shell.html phosphene/web.lg)

Both built with no source workarounds (the `identity` around `byte-array`
stays but may no longer be needed). Pages: VM 2.6 MB, lowered 2.9 MB; each
TinyGo build took 5–6 min on a heavily loaded machine.

Headless Chromium, canvas at 80×48 px, 120 frames, two interleaved runs on a
machine with a load average of 14–227 (from other work), so treat these as
rough; the VM-to-lowered ratio is the useful part. worker fps:

| build                      | plasma   | milk     | superscope |
|----------------------------|---------:|---------:|-----------:|
| browser, VM, TinyGo        | 2.1–3.5  | 3.3–5.4  | 6.8–7.7    |
| browser, lowered, TinyGo   | 19.5–19.7| 12.1–16.1| 11.3–16.1  |

- `lg compile -w` now runs in the browser (it only ran in Node in October),
  and buys 2–6× over the VM there; the October VM numbers on a quieter
  machine were 7–11 fps.
- The output stage (`rgba!` + `surface/present`) is 17–27 ms a frame, a third
  of the lowered frame time: the next target, before the audio bridge.

### The output stage, 2026-12-15

`web.lg` now times packing (`rgba!`) apart from `surface/present` (`pack-ms`).
In the TinyGo page at 80×48 px: out 23–28 ms a frame, of which pack 22–27 ms,
so `present` (one copy into a JS `Uint8Array`, transferred to the page) costs
under half a millisecond. Natively the whole output stage is 0.6 ms.

`rgba!`'s output buffer is now `^bytes`, and the `identity` workaround is gone,
so the buffer lowers as a typed array. What still boxes: every double-to-int
conversion (`int`, `long`, `unchecked-int`, `unchecked-long`) lowers to
a native primitive that boxes (`rt.Int(vm.Float(x))`, nooga/let-go#1185), so `fb/c8` returns a `vm.Value` despite a
`^long` hint, and each byte goes through the generic `rt.CoreAsetf`. That is
cheap natively and about 40× slower under TinyGo. `math/exp` is a var call too
(nooga/let-go#562). The fix is upstream: native lowering of `int`/`long` on a
double.
