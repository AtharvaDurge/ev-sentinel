# Gate 5 quality record

- Model fitting: **not performed**. All source result files preserved.
- Data: **PASS** — 240 shards / 1,584,000 zone-hour rows, every original field exactly equal after decoding. 275 coordinates, 181 daily summaries, 8 training profiles, 930 copied result rows (see data_verification.json for the breakdown).
- Simulated DOM test: **PASS** — ten randomly seeded zone-hours, four displayed numerical fields each checked exactly; current warning state also matched. A saturated row shows the forecast-time warning. All eight Evidence tabs render and all six model horizon/weighting combinations match source rows. Zero errors in the simulated DOM test.
- Timings: simulated DOM startup 57 ms and first-day processing 32 ms (not real-browser load times). The initial D3 + metadata + app and CSS are loaded locally; no daily or evidence shard required at start.
- Browser acceptance: **NOT VERIFIED** — the actual headless Chrome debugger did not become reachable, and the in-app browser explicitly rejected file URLs. The real local-file rendering, actual console, real load time, motion smoothness, visual screenshot inspection, and HTTP-browser smoke test remain unverified. Run.cmd launched and printed the fallback address, but the environment did not permit a successful HTTP browser request. A real Windows browser check is still required; the provided browser test script can automate it if Chrome DevTools is accessible. We do not claim real-browser checks passed.
- The dashed warning band preserves true interval bounds (no fabricated wider coverage).
- Unpacked and ZIP sizes are recorded at packaging time in the delivery response.
