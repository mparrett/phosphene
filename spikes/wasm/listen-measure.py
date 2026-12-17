"""Loads the spike page with ?src=live in headless Chromium (fake mic, or the
page's ?in=pulse tone) and prints capture start-up, frame rate, and the delay
from each pulse to the beat the guest reports. Usage: listen-measure.py BASE_URL QUERY..."""
import json
import statistics
import sys

from playwright.sync_api import sync_playwright

base, queries = sys.argv[1], sys.argv[2:]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                "--autoplay-policy=no-user-gesture-required",
                                "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    for q in queries:
        page = b.new_page(viewport={"width": 1280, "height": 800})
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errs.append(m.text))
        page.goto(f"{base}/?src=live&{q}")
        try:
            page.wait_for_function("window.__phos && window.__phos.done", timeout=300_000)
        except Exception as e:
            errs.append(f"timeout: {e}")
        st = page.evaluate("window.__phos")
        d = st.get("done") or {}
        # Each beat against the latest pulse before it; a beat with none
        # within a period is a false hit.
        lat, false_hits = [], 0
        for bt in st["beats"] if st["pulses"] else []:
            prior = [t for t in st["pulses"] if t <= bt["at"]]
            if prior and bt["at"] - prior[-1] < 600:
                lat.append(bt["at"] - prior[-1])
            else:
                false_hits += 1
        out = {"q": q, "listen": st.get("listen"),
               "listen_s": round(((st.get("listenAt") or 0) - (st.get("ready") or 0)) / 1000, 2),
               "frames": d.get("frames"), "worker_fps": round(d.get("fps", 0), 1),
               "sim_ms": round(d.get("sim-ms", 0), 1), "samples": d.get("samples"),
               "beats": len(st["beats"]), "false_hits": false_hits if st["pulses"] else None, "errors": errs[:3]}
        if st["pulses"] and st["beats"]:
            out["pulses_in_span"] = sum(1 for t in st["pulses"] if st["pulses"][0] <= t <= st["beats"][-1]["at"])
        if lat:
            out["latency_ms"] = {"median": round(statistics.median(lat)), "min": round(min(lat)),
                                 "max": round(max(lat)), "n": len(lat)}
        print(json.dumps(out), flush=True)
        page.close()
    b.close()
