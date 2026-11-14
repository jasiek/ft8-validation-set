# PLAN.md — a brand-new FT8 validation set

**Goal**: real recordings in which every scored decode can be **confirmed as actually transmitted**, delivered in
three nested, diverse sizes: **small** (4 decoders in ≤ 10 min), **third** and **full**. The design rules and
their measured reasons are in `CLAUDE.md`, under "Design of the new validation set".

**How to use this file**

- Work top to bottom.
- Tick `[x]` when a step's "Done when" is met, and add the date and the numbers you measured under it.
- Leave `[ ]` with a short note when you stop part-way.
- If a measurement contradicts a rule in `CLAUDE.md`, update the rule *and* its reason, and say so here.
- Branch: `new-validation-set-rules`. Don't touch runs 1–4 or `main`.

Status at hand-off: **2026-11-15**. Phases 0 and 1a are done; everything after is open.

---

## Phase 0: survey and design (done)

- [x] **Restore and re-derive runs 1–4 exactly** (2026-11-14). Restore matched 1474/1474 files for run 3 and
  1838/1838 for run 4. jt9 3.0.2 reproduces `decodes.txt`; `verify.py` reproduces the tiers; the `shasum`
  recipe reproduces the manifests.
- [x] **Receiver locations** (2026-11-15). 1,255 of 1,256 receiverbook receivers have coordinates; 596 were
  confirmed within 10 km by an independent source. The scanner wasn't kept. To redo it, fetch one status page
  per receiver and compare each independent locator with receiverbook's lat/lon:
  - Kiwi `/status`: `grid=` (ignore `RF82CI`)
  - WebSDR `/~~orgstatus`: `Qth:` (can be 10 characters)
  - the operator's PSK Reporter `rl`, for a callsign in the station label
  - OpenWebRX `/status.json` only copies receiverbook's coordinates, so it isn't independent.
- [x] **How good PSK Reporter is as ground truth** (2026-11-15): one upload per reporter per callsign every
  ~20 min; 75–77 % `slot`; no SNR bias; latency fine within the 12 min tail.
- [x] **Cross-confirmation between our receivers** (2026-11-15): 70 % cross-confirmed, 99.5 % identical text,
  92.0 % confirmed by either source, 0 of 64 `unconf` cross-confirmed.
- [x] **Self-confirmation through nearby reporters** (2026-11-15): 64 of 85,426 `slot` confirmations (0.07 %)
  rest only on reporters within 50 km.
- [x] **Set sizes and costs** (2026-11-15): small = 16 blocks for ft8-nn, ft8_lib, jt9 and JTDX (defaults);
  full ≥ 4,000 slots.
- [x] **Rules written into `CLAUDE.md`.**

## Phase 1: UberSDR as a second receiver source

- [x] **1a. Prototype recorder `tools/ubersdr.py`, plus a 150 s test** (2026-11-14 23:44 UTC, K3FEF, 40 m).
  - 9 slots and 447 jt9 decodes from lossless PCM.
  - Frequencies vs the instance's own decodes: median 0.0 Hz, at most 2 Hz.
  - Our clock vs the server's: 3–13 ms. Packet latency: median 45 ms, 99th percentile 396 ms.
  - Found that the source's comments are wrong: all header fields are little-endian, and the "RTP" field is GPS
    time in ns. The spot `timestamp` is the end of the slot.
  - Run it with: `/opt/homebrew/bin/python3.14 -I tools/ubersdr.py record <url> <band> <outdir> <seconds> [--directory instances.json]`
- [ ] **1b. Explain why our jt9 and the instance's decoder overlap so little.** Only 92 messages matched in the
  test, against 447 of ours and about 109–352 of theirs; the window arithmetic was rough.
  - Redo the match by (slot = `timestamp` − 15 s, normalised message).
  - Check whether `/ws/dxcluster` spots include more than this instance's own decodes (look at the fields
    and the server code `dxcluster*`/`digital*`).
  - Check which bands and decode depth the instance's skimmer uses.
  - *Done when* the overlap is explained and the result is written down. Same audio and a similar decoder should
    agree on most strong signals.
- [ ] **1c. Check the timing of a 10-minute recording.** Expect `gaps` = 0, `overlaps` = 0, jitter ≤ 1 ms, and a
  `zero_timestamp_packets` count; confirm that the 1970 packet was a one-off.
  - *Done when* `stream_stats.json` is clean and jt9's DT median matches a Kiwi on the same band at the same time
    within 0.1 s.
- [ ] **1d. Reliability**: reconnect and retry (none yet; copy `kiwi.record_slots`' backoff), respect
  `max_session_time` and the inactivity timeout, and handle `allowed: false`.
  - *Done when* a 35-minute recording survives a forced disconnect, with only the slots that were actually
    missing lost.
- [ ] **1e. Integrate**: let `val.py record` drive Kiwis and UberSDR instances side by side (one shared spot
  capture). `meta.json` gets `type`, `grid`, `gps_enabled`/`gps_good` and `passband_hz`, and never
  `distance`/`bearing`. Decide whether `val.py` moves to Python 3.14 or calls `ubersdr.py` as a subprocess.

## Phase 2: scoring tooling (`verify.py`)

- [ ] **2a. The 50 km rule for `slot`**: ignore reporters within 50 km of the receiver, using their `rl`;
  reporters with no locator count as far away.
  - *Done when* runs 1–4 lose exactly the 64 confirmations measured in Phase 0. That measurement used
    `verify.py`'s own matching (`freq_offset`, `same_slot`, `FREQ_TOL`). It counted a `slot` decode as
    "near only" when every matching reporter had an `rl` locator whose centre was ≤ 50 km from the receiver's
    `meta.json` lat/lon. Reporters with no locator counted as far away.
- [ ] **2b. The `xconf` tier**, as defined in `CLAUDE.md`:
  - same band, ≥ 50 km apart, ±50 Hz after both offsets, similar DT, same normalised text
  - no a-priori confirmer, nothing addressed to an UberSDR instance's own callsign or `K1ABC`
  - any decoder at either end; UberSDR spot captures (`ubersdr_spots.jsonl`) also usable as confirmers
  - *Done when*, on runs 1+2, 3 and 4, it gives about 70 % cross-confirmed and 92.0 % confirmed (`slot` or
    `xconf`), with 0 `unconf` cross-confirmed.
- [ ] **2c. `--set sets/<name>.txt`**: score only the listed blocks; lead-in slots are decoded but not scored.
- [ ] **2d. Unit tests** for the tier logic on small hand-made inputs: same text, hashed calls, two messages
  from one sender in a slot, a-priori markers, the 50 km boundary.

## Phase 3: recording tooling

- [ ] **3a. Pick receivers in groups per band** in `val.py`: N = 3–4 per band, each ≥ 50 km apart, within about
  1,500 km, with a known location (≥ 2 decimals, checked against `grid=`/`rl`, ignoring `RF82CI`). Kiwis and
  UberSDR mixed.
- [ ] **3b. A receiverbook snapshot tool** (the flatten recipe is in `CLAUDE.md`). Save the snapshot with the run.
- [ ] **3c. Decide where the new set lives**: a new repo (e.g. `ft8-validation-set-v2`) or a `v2/` folder here.
  It needs its own run numbering and manifests either way. **Ask the user.**
- [ ] **3d. A dry run**: one 30-minute run with 2 bands × 3 receivers. *Done when* it passes the acceptance
  rules in `CLAUDE.md` (jt9 `unconf` ≤ ~0.1 %, `slot` ≥ ~70 %, confirmed ≥ ~85 % on 3+ receiver bands).

## Phase 4: recording campaign (5–6 runs)

Fill in the date, bands, regions and receivers as each run is recorded. Rotate so the whole set covers 160–10 m,
every continent, and day, dawn/dusk and night.

| # | UTC start | Bands | Regions | Receivers | Slots | Passed? |
|---|---|---|---|---|---|---|
| 1 | ~00:00 | | | | | [ ] |
| 2 | ~06:00 | | | | | [ ] |
| 3 | ~12:00 | | | | | [ ] |
| 4 | ~18:00 | | | | | [ ] |
| 5 | another day | | | | | [ ] |
| 6 | another day (if slots < 4,000) | | | | | [ ] |

- [ ] **4a.** The total is ≥ 4,000 slots, and every band 160–10 m and every continent appears at least once.

## Phase 5: build the sets

- [ ] **5a. A set builder** writing `sets/small.txt`, `sets/third.txt` and `sets/full.txt`, with the seed and
  commit at the top, using the selection rules in `CLAUDE.md`.
- [ ] **5b. Time the small set** with ft8-nn (`bench/run_real.py`), ft8_lib, jt9 and JTDX (defaults) on the M4
  mini (8 workers) and the M1 (6 workers). *Done when* it's ≤ 10 min on both. Check `pmset -g log` for sleep
  first.
- [ ] **5c. Check the sets agree**: run the four decoders on small and third. Write down whether they rank
  the decoders the same way, and measure how much the *differences* between decoders vary on small (not yet
  measured).

## Phase 6: publish

- [ ] **6a.** Pack (never in place), round-trip check against the manifests, write the README
  (sources/credits from `selection.json`, the confirmation tiers, the set sizes).
- [ ] **6b. ft8-nn sync**: archive the runs in `collect/runs/`, update `docs/data-collection.md`, point
  `compare_decoders.py` at the new sets.
- [ ] **6c. Commit and push**, only when the user asks.

## Open questions for the user

- Where the new set lives (3c).
- Whether `val.py` moves to Python 3.14 (1e).
- Whether the new set may use UberSDR's own spots as `xconf` confirmers, given that they come from a skimmer we
  don't control (2b).
