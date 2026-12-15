# phosphene — plan

A full-screen terminal music visualizer in let-go. Wav or mp3 in, awe out.
Winamp-plugin lineage; demoscene × linux × agentic coding × desert rave.

## Architecture

- **Decode:** `ffmpeg` → raw mono (and stereo, for XY) PCM in a temp file.
- **Analyze up front:** one pass over the track computes per-frame FFT
  bands, envelopes, beat onsets and loudness, so the render loop does no FFT
  and the effects can react a moment ahead of a kick.
- **Play:** `afplay` in the background; frames follow the wall clock from its
  start. Live input (`--mic`, or `--pcm` for Slab) skips decode and
  pre-pass: samples stream into a ring and onsets are found per hop.
- **Render:** half-block `▀` cells (fg/bg truecolor = 2 px per cell) into a
  framebuffer, written as one string per frame; braille for fine line work.
- **Keys:** `←/→` switch effect, `space` pause, `q` quit.

## Runtime direction

The full vision runs on AOT-lowered kernels; the bytecode VM, with live
editing, is a phase on the way. Don't over-tune for the VM.

- Hot loops live in kernel fns written to lower: flat `double-array`s with
  `^doubles` / `^double` / `^long` hints, `aget`/`aset`, no maps, closures or
  seqs inside the loop. nooga/let-go#1057 lowers these to native accessors
  (~230× the VM on a 1M-element sum).
- Loop bodies use `(if test (do … (recur …)) …)`, not `(when test … (recur …))`
  — the `when` spelling fails in AOT legalize (noted in #1057).
- On the VM, render at a reduced internal resolution (`--scale`) to stay
  watchable. As of 2026-10-10 the VM costs ~150 ns per primitive op and
  futures don't run in parallel.
- Deferred: shipping an AOT build that still supports eval (see #1008), which
  would bring live editing to the fast path.

## Sprint 1 — scope (tagged by the user)

Work top to bottom. Tick each box when it runs end to end on a real track.

- [x] Core: decode, analysis pass, playback sync, framebuffer + half-block
      renderer, key loop, clean terminal restore on exit/crash
- [x] **Geiss-style plasma flow** — smooth color fields pushed through a
      displacement map; bass drives flow speed
- [x] **MilkDrop-style feedback warp** — each frame zooms/rotates/fades the
      last one, a new waveform drawn on top; per-preset warp params
- [x] **AVS-style superscope** — presets are small lg fns from
      (i, n, wave sample, bands, t) → point; several built-in presets
- [x] Preset switching and crossfades between the three engines
- [x] Post FX that serve 1–3: bloom-ish glow, palette cycling
- [ ] Stretch: **live preset editor** — a legmacs-style mini editor pane where
      you edit the actual lg of a superscope/warp preset and it hot-reloads

## Backlog — demoscene sprint (later)

Tunnel · rotozoomer · plasma + copper bars · metaballs · fire (aafire) ·
voxel landscape over the scrolling spectrogram · starfield / warp jump ·
vector balls / dot sphere morphs.

## Backlog — other ideas from the original menu

G-Force/Magnetosphere particles · cava-style spectrum bars · XY Lissajous
scope · WMP kaleidoscope symmetry · laser fans over dunes · token rain ·
wavefunction interference · raymarched SDF · strange attractor · spectrogram
waterfall · CRT/chromatic-aberration post chain · beat-synced director ·
agent-style HUD strip.

## Backlog — streaming

Queue with `n` for next · `o` to type a URL · ICY StreamTitle in the HUD ·
`--delay` lookahead so beats lead the sound · crossfade between tracks, either
through soundstream as the queueing daemon (phosphene plays its Icecast mount)
or in-process through let-go's `*audio*` mixer once lg can stream to it
(nooga/let-go#1127, draft).

## Later phase

Browser build. let-go's WASM build has no `os/sh` or `net`, so samples
have to come in from JS: an AudioWorklet writing into a SharedArrayBuffer
ring. `live.lg` already polls a ring per frame, so only its feed changes;
files would play and decode in the browser and go through that same path.

As of 2026-10-18 this needs nothing new upstream. phosphene would ship a
small Go package registering an audio-input namespace (nooga/let-go#1064),
linked into the `lg -w` page with `-w-module`/`-import`, and a page script
that owns the AudioContext. mparrett/undertone#45 has that split for
output (worker fills the ring, page plays it); phosphene's is the reverse,
mic → worklet → ring → worker. TinyGo for `-w-module` builds is
nooga/let-go#1077, merged 2026-10-21.

Hosting needs COOP/COEP headers for SharedArrayBuffer.

Frame rate under WASM, measured 2026-10-18 on branch `spike/wasm` (method
and full tables in its `spikes/wasm/README.md`; single runs on a loaded
laptop, ±30%): the VM built with TinyGo, drawing to a canvas at 80×48 px
(the terminal's 160×48 cells at `--scale 2`), runs plasma 10.7, milk 7.4
and superscope 11.6 fps. Native wasn't measured at that size; at 160×96 px
the browser is 3.3–3.7× slower than native (TinyGo) and 6.6–8× (stock Go),
so a browser build means TinyGo. Draw to a canvas: ANSI through xterm.js
cost 75 ms a frame against 10 ms to pack RGBA. `lg compile` buys 2–3×
natively; its WASM runs were in Node, not the browser, so the gain there is
unmeasured. The TinyGo page is 2.6 MB (stock Go 8.5 MB). The two `lg compile` failures the spike
hit, nooga/let-go#1081 and #1082, were fixed 2026-10-21.

## Log

Each loop iteration appends one line: date, what landed, what's next.

- 2026-10-10 — core landed: ffmpeg→perl→lg decode, onset pre-pass, per-frame
  FFT features (MilkDrop-style bass/mid/treb), float RGB half-block fb with
  `--scale`, afplay sync with pause via SIGSTOP, HUD, `--dump`/`--bench`, and
  a diagnostic `scope` effect. VM: ~12–16 fps live at 160×48 cells, scale 2.
  Next: Geiss plasma.
- 2026-10-10 — plasma landed: LUT sum-of-sines kernel, domain-warped by
  bass, cosine palettes with dark troughs (ribbons on black), rotating every
  16 beats; frame blend for flow. Headless dumps now seed clock/beats from
  track time. VM: ~8–10 fps live at scale 2 (draw ~30 ms, ansi ~58 ms).
  Next: MilkDrop feedback warp.
- 2026-10-10 — milk landed: 32×18 warp mesh with per-frame and per-vertex
  preset fns (zoom/rot/dx/dy/warp/decay), bilinear resample kernel, waves
  (circle, line, pseudo-XY) alpha-blended so feedback can't run away. Four
  presets: event horizon, lightspeed, desert wind, quantum foam; rotates every
  32 beats. VM: ~10 fps at scale 2. Next: AVS superscope.
- 2026-10-10 — superscope landed: AVS-style presets as one namespace each
  under phosphene.scopes (:init/:frame/:beat/:point, :lines or :dots,
  optional MilkDrop movement under the trails), a 3D kit (rot3, proj, hue).
  Five presets: double helix, torus knot, rose bloom, orb, aurora. `--preset
  N` pins one. eval/load-string work on the VM, so the stretch editor is
  feasible. VM: ~19–21 fps live at scale 2. Next: preset switching + fades.
- 2026-10-10 — director landed: every effect×preset is a scene; auto mode
  interleaves engines and switches every 32 beats (30 s fallback); a new scene
  is seeded with the frame on screen and crossfaded over 1.5 s, so feedback
  effects morph out of the old picture. Keys ←/→, a. Next: post FX.
- 2026-10-10 — post landed: half-res bright-pass + separable box-blur bloom,
  hue-rotation matrix wobbling with treble and kicking on beats, vignette,
  beat exposure lift; runs on the displayed frame only and scenes seed from
  the pre-post frame. Keys b / c, `--no-post`. Sprint 1 done except the
  stretch editor. VM, as of today: ~15–20 fps at 160×48 cells, scale 2,
  noisy under machine load.
- 2026-10-11 — live input landed: `--mic` runs ffmpeg as a localhost PCM
  server and `--pcm PORT` attaches to any other (Slab's way in); a future
  reads `net/read!` byte-arrays into a 4 s ring, onsets run hop by hop with
  the pre-pass rule, auto-gain tracks a slow peak. A socket because lg can't
  yet read a running child's stdout. VM: 10–17 fps at 160×49 cells, scale 2,
  fed a streamed track. Next: a real mic run.
- 2026-10-12 — real mic run works; review fixes: denied-mic silence shows
  "no signal", connect waits out the macOS permission prompt, ffmpeg exits
  on its own if phosphene dies. Next: tune live input (hiss under the gain
  cap, onset thresholds).
- 2026-10-17 — live tuning: a noise gate closes on input that is both
  spectrally flat and steady, so room hiss reads as silence while tones,
  drones and music pass. Onsets on bass-cut input (Sodium through a 200 Hz
  high-pass) already hold up, 224/250 with ~20% extra, so the rule is
  unchanged; bass normalisation was tried and made no difference. Tests pin
  the onset threshold and band curve. Next: check the gate and onsets
  against a real room and a laptop speaker.
- 2026-10-29 — wasm spike wrapped: frame-rate results recorded under Later
  phase, branch `spike/wasm` kept for the harness. Next: HTTP stream input
  (spec in project-docs, 2026-10-29).
- 2026-11-13 — subpixel spike (`--sub bayer|rgbw|lcd|scan`, 2026-10-13) kept
  for reference on branch `spike/subpixel` (e4fafaf, with its comparison
  sheets); probably won't adopt it. Next: HTTP stream input.
- 2026-11-14 — HTTP stream input: a positional `http(s)://` argument starts
  one ffmpeg that plays the stream through audiotoolbox and writes the tap to
  its stdout, which a future reads into the same ring as `--mic` (lg reads a
  child's stdout fine; only `read-line` on a pipe is broken, nooga/let-go#961).
  Space pauses by stopping ffmpeg; `--mute` paces with `-re`; a finite URL
  quits at its end; headless modes refuse URLs. Played an Icecast stream and
  MP3 and OGG URLs. Next: the streaming backlog.
- 2026-11-15 — native build: `just build` runs `lg compile` over every
  namespace (145 fns lower; the scopes with no lowerable defns stay
  bytecode). Draw+listen ms/frame at 160×96 px, let-go main e37ed200, VM →
  native: plasma 60 → 28, milk 71 → 47, superscope 43 → 14; ANSI encoding
  ~15 → ~5. `-lowered-core` made no difference. Workarounds for lg compile
  bugs: the entry namespace is `phosphene.cli`, not `phosphene.main`, and
  its private fns aren't named `director` or `live` (fixes open as
  nooga/let-go#1128 and #1126); the entry call is a bare `(-main)`, since
  `(apply -main ...)` runs `-main` twice in the binary (#1072). Next: once
  those merge, drop the renames and pass only the entry file (#1130).
- 2026-12-15 — dropped the lg compile workarounds against let-go main
  9a1416fc: the entry is `phosphene.main` again, with `director`, `live`
  and `(apply -main *command-line-args*)`, and `just build` passes only
  main.lg with `-whole-program`. Its frames match the old binary's and the
  VM's byte for byte on all four engines, and frame time is unchanged
  within noise. A Codex experiment (project-docs let-go-lab, 2026-12-15)
  cut milk from 44 to 24.5 ms/frame by calling `milk/draw` directly
  instead of the scene map's `:draw`, which suggests a fn stored in a map
  misses its lowered code; `-whole-program` doesn't change that. Next:
  reduce it to a let-go repro and file it upstream
  with phosphene as the reproducer, and take its `post.lg` and `milk.lg`
  kernel changes.
- 2026-12-15 — each engine's `effect` map holds `#'init` and `#'draw`, not
  the fns: a map built at load kept the bytecode fns, since `lg compile`
  installs the native ones after the namespace loads (nooga/let-go#1183).
  Natively at 160×48 cells, best of five on a heavily loaded machine:
  plasma 77 → 19.5 ms/frame, milk 109 → 24, superscope unchanged; frames
  identical. Next: the WASM spike on current main.
- 2026-12-15 — WASM spike rebuilt on current main, branch `spike/wasm-2`
  (results in its `spikes/wasm/README.md`). `lg compile -w` with TinyGo now
  builds and runs in the browser with no source workarounds, 2.9 MB.
  Canvas at 80×48 px, rough (machine heavily loaded): lowered 12–20 fps
  against the VM's 2–8, so the browser build should be the lowered one.
  The output stage (`rgba!` + `surface/present`) is a third of the frame.
  Next: trim that, then the AudioWorklet input bridge.
