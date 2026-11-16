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

Status at hand-off: **2026-11-16**. Phase 0 is done. The UberSDR approach (old Phase 1) is **dropped**
(decision 4); Phase 1 restarts with OpenWebRX. Everything after is open.

## Decisions (user)

1. **The new set replaces runs 1–4, which will be deleted** (2026-11-15). This happens last (6c), once the new
   set is published: tag the old data first, then delete it with a normal commit, never a history rewrite.
2. **Python 3.14** for all tools (2026-11-15; step 1g).
3. **Spots from SDRs count as confirmations** (2026-11-15), including an SDR's own real-time decodes. ft8-nn is
   expected to decode far more than the other decoders, so its exclusive decodes get a **stronger
   confirmation**: other SDRs decoded the same message at the same precise moment (same slot, tight frequency
   and DT), even though no other decoder found it on our receiver. This is `xconf-strict` in `CLAUDE.md`;
   steps 2b-strict, 2e and 3e.
4. **No UberSDR; OpenWebRX instances from receiverbook.de instead** (2026-11-16). UberSDR instances don't decode
   in real time, so their decode feeds can't confirm a decode in a given slot (consistent with the old 1b test:
   only 92 of our 447 jt9 decodes matched the instance's feed). Use only **OpenWebRX instances listed on
   receiverbook.de that decode FT8 in real time**, both as live confirmers and, if their audio is good enough
   (1d), as recorded receivers. KiwiSDRs stay the main audio source.
5. **r01–r03 keep their Kiwi recordings and PSK Reporter spots** (2026-11-16). Their UberSDR recordings and
   UberSDR decode feeds are left out of scoring and the set (step 2f). Only bands that still have 3+ Kiwis
   count towards the campaign.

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

### What the dropped UberSDR approach left behind (2026-11-16)

- **`tools/ubersdr.py`** (committed): lossless PCM recorder plus the instance's decode feed. Retired in 1h.
- **`runs/r01`–`r03`** (untracked, not in Git): recorded 2026-11-15 with a planner that mixed Kiwis and UberSDR
  instances, plus 63–65 UberSDR decode feeds as "spotters". Their `xconf` numbers (22–23 %) and "confirmed"
  (97.9–99.7 %) lean on those feeds, so **they don't count**.
  - r01: 40 m + 80 m, 6 receivers (4 UberSDR). r02: 15/17/10 m, 9 receivers (3 UberSDR).
    r03: 20 m, 4 receivers (3 UberSDR). Without UberSDR: r01 has 1 Kiwi per band, r02 has 3 on 15 m, 3 on
    17 m and none on 10 m, and r03 has 1.
  - Decision 5: keep the Kiwi parts and re-score (2f).
- **`runs/r04`, `r04-failed`**: Asia/Oceania found only 1–3 Kiwi candidates per band; nothing recorded.
- **`runs/r05`–`r07.log`**: scheduled runs that never started (no process running on 2026-11-16). Re-plan them.
- **The planner and scheduler that made r01–r04 aren't in this worktree, ft8-nn, or `~/github`.** Their logs
  (`plan.log`, `snapshot.log`, `record.log`) show what they did. Find them or rebuild what's needed in 3a/3b.

## Phase 1: OpenWebRX (receiverbook.de) as the real-time confirmer source

The point of this phase is the property UberSDR lacked: **a decode from the instance, tied to its slot, arriving
while the run is live.**

- [ ] **1a. Find the OpenWebRX instances that decode FT8.** The 2026-11-04 `receivers.json` has 425 OpenWebRX
  entries (`type == "OpenWebRX"`); take a fresh snapshot (3b recipe).
  - For each, check that it's online and which bands its profiles cover, and whether FT8 decoding is available
    (the mode list the server sends on connect; needs WSJT-X on the server). Note OpenWebRX vs OpenWebRX+
    (`version`).
  - From `/status.json`, **keep only** location, version, profiles/bands and user counts. Drop admin e-mail and
    anything else personal.
  - Record the free-client rule each instance allows (we must leave ≥ 2 free).
  - *Done when* the counts are written here: instances with FT8, per band and per continent, and how many pass
    the free-client rule. These counts set the target in 3e.
- [ ] **1b. Read the protocol from the source** (the encoder, not the comments; see Gotchas in `CLAUDE.md`).
  Pin the commit you read, for OpenWebRX and OpenWebRX+ if they differ. Find out:
  - the WebSocket handshake, how to tune to a band's FT8 dial frequency and select the FT8 decoder;
  - **the decode message**: fields, how the slot is identified, `dt` precision (jt9 gives 0.1 s), frequency
    (absolute or audio offset), and whether jt9's **a-priori markers** (`a1`–`a7`, `?`) survive. If they're
    stripped, decide how to apply the no-a-priori rule (e.g. treat messages addressed to the instance's own
    callsign as suspect, as before);
  - whether decoding runs **per client session** (costs the operator CPU: one session per instance, at most)
    or comes from a background decoder;
  - whether the instance also uploads to PSK Reporter, and under which callsign (so a confirmation isn't counted
    twice, and the 50 km rule can apply to it);
  - the audio: codec (OpenWebRX's ADPCM is lossy), whether uncompressed audio can be requested, sample rate,
    and timestamps;
  - session limits, inactivity timeout, and the "server full" reply.
  - *Done when* the facts are written into `CLAUDE.md` (replacing the UberSDR section), each with its source line.
- [ ] **1c. Prototype `tools/openwebrx.py`** (stdlib, Python 3.14): connect, tune, select FT8, and write the
  instance's decodes to `owrx_decodes.jsonl` with our receive time. Keep the `ft8-recorder` ident/user agent.
  Test for 150 s against a Kiwi on the same band at the same time, decoded by our jt9.
  - Match by (slot, normalised message); measure Δf after both offsets and ΔDT after each side's median offset.
  - *Done when* the test shows the decodes are **real time**: every slot of the session produces decodes (or
    is genuinely empty), each decode arrives within ~30 s of its slot's end and names its slot, and our jt9 and
    the instance agree on most strong signals. Write the overlap, Δf, ΔDT and latency here.
- [ ] **1d. Decide whether to record OpenWebRX audio too.** Only if the audio is lossless (or the loss is shown
  not to change jt9's decodes on a test) and slot timing is measurable.
  - *Done when* the decision and its measurement are written here. If no: OpenWebRX is confirmer-only, and all
    recorded audio comes from Kiwis.
- [ ] **1e. Check the timing of a 10-minute session** (and of the audio, if 1d says yes): no gaps, no skipped
  slots, decode latency stable.
  - *Done when* the numbers are written here and the instance's DT median agrees with a Kiwi on the same band
    within 0.1 s (after offsets), or the real spread is recorded.
- [ ] **1f. Reliability**: reconnect and retry (copy `kiwi.record_slots`' backoff), respect session limits and
  the inactivity timeout, back off on "full" or busy.
  - *Done when* a 35-minute session survives a forced disconnect, losing only the slots that were actually
    missed.
- [ ] **1g. Integrate**: `val.py record` drives the Kiwis (audio) and the OpenWebRX decode streams side by side,
  with one shared PSK Reporter capture. Per-instance `meta.json` gets `type`, `grid` (if known), `version`,
  `callsign`, `lat`/`lon` and the bands; nothing personal.
  - **Python 3.14 is decided**: bump `.tool-versions` to an installed 3.14. asdf only has `3.14.2t`, a
    free-threaded build, so install a normal 3.14.x, or decide that `t` is fine.
  - *Done when* every tool runs on it, and the restore and re-derive checks for run 4 still match byte for byte
    (`CLAUDE.md`, common tasks).
- [ ] **1h. Retire UberSDR.** Do this **right after 1b** (user, 2026-11-16), so the OpenWebRX facts replace the
  UberSDR text in one edit; it's listed here only to keep the numbering. Remove `tools/ubersdr.py` (normal commit), and in `CLAUDE.md` replace the UberSDR
  section and every UberSDR mention (tools table, environment, tiers, recording rules, privacy) with OpenWebRX,
  keeping one short paragraph on why UberSDR was dropped.

## Phase 2: scoring tooling (`verify.py`)

- [ ] **2a. The 50 km rule for `slot`**: ignore reporters within 50 km of the receiver, using their `rl`;
  reporters with no locator count as far away.
  - *Done when* runs 1–4 lose exactly the 64 confirmations measured in Phase 0. That measurement used
    `verify.py`'s own matching (`freq_offset`, `same_slot`, `FREQ_TOL`). It counted a `slot` decode as
    "near only" when every matching reporter had an `rl` locator whose centre was ≤ 50 km from the receiver's
    `meta.json` lat/lon. Reporters with no locator counted as far away.
- [ ] **2b. The `xconf` tier**, as defined in `CLAUDE.md`:
  - same band, ≥ 50 km apart, ±50 Hz after both offsets, similar DT, same normalised text
  - no a-priori confirmer, nothing addressed to an OpenWebRX instance's own callsign or `K1ABC`
  - any decoder at either end; OpenWebRX decode streams (`owrx_decodes.jsonl`) also usable as confirmers
  - one confirmer per station: an OpenWebRX instance's stream and its own PSK Reporter uploads count once
  - *Done when*, on runs 1+2, 3 and 4, it gives about 70 % cross-confirmed and 92.0 % confirmed (`slot` or
    `xconf`), with 0 `unconf` cross-confirmed.
- [ ] **2b-strict. Measure the tolerances for `xconf-strict`** on runs 1+2, 3 and 4, from jt9 pairs of the same
  message in the same slot on two receivers ≥ 50 km apart.
  - Measure the spread of Δf (after both receivers' frequency offsets) and ΔDT (after each receiver's median
    DT offset; estimate that the same way as `freq_offset`).
  - Set the tolerances at about the 99th percentile. Expect a few Hz and a few tenths of a second; write the
    real numbers here.
  - For OpenWebRX stream confirmers, measure their own Δf/ΔDT spread from the dry run (3d) the same way, with a
    per-instance DT offset (their clock is the server's). Use DT only if 1e shows it's precise enough.
  - Then implement `xconf-strict` in `verify.py`. Use it for decodes no other decoder found on our receiver, and
    add the `unconfirmable` bucket (`CLAUDE.md` tiers 4 and 6).
  - *Done when* the tolerances are written down and the tier runs on runs 1–4. jt9 has few exclusives, so check
    with JTDX/ft8-nn outputs if available (ft8-nn `data/val/`, probably only on the mini).
- [ ] **2c. `--set sets/<name>.txt`**: score only the listed blocks; lead-in slots are decoded but not scored.
- [ ] **2d. Unit tests** for the tier logic on small hand-made inputs: same text, hashed calls, two messages
  from one sender in a slot, a-priori markers, the 50 km boundary, the `xconf-strict` tolerance edges, an
  OpenWebRX instance counted once across its stream and its PSK Reporter uploads.
- [ ] **2e. Decode every recorded SDR with all four decoders**, ft8-nn included. Other receivers' ft8-nn
  decodes are what can confirm ft8-nn's weak exclusive decodes.
  - Also run each decoder on an **all-zero slot**. If it produces any decode, that decode could repeat across
    receivers with zero-filled gaps, so exclude gap slots from confirmation.
- [ ] **2f. Re-score r01–r03 on their Kiwis only** (decision 5).
  - Leave out the UberSDR receiver folders and `spotters/`: they mustn't be confirmers or scored receivers.
    **Don't delete them.** They're untracked and the only copy, so move them aside (for example to
    `runs/rNN/excluded-ubersdr/`), keep them out of the manifests, and ask before removing them for good.
  - Rebuild `selection.json`, `session.json` (`receivers`, `spotters`) and the manifest as **new** files for
    the Kiwi-only view, or regenerate them, so nothing still points at UberSDR. These folders aren't published
    yet, so the never-edit-manifested-files rule doesn't apply to them.
  - Score with 2a/2b: `slot` from PSK Reporter (50 km rule), and `xconf` only between the remaining Kiwis.
  - Expected to remain usable: **r02 15 m** (f1jeksdr1, shtsf, hb9re) and **r02 17 m** (autreradioautreculture,
    5.10.166.25, kiwisdr56). r01 40 m/80 m, r03 20 m and r02 10 m have fewer than 3 Kiwis, so they fail the
    3+ receiver acceptance rule. Keep their Kiwi audio as material, but don't count them as campaign runs.
  - *Done when* the jt9 tiers for every remaining band are written here, and r02 15 m/17 m pass (or don't) the
    acceptance rules in `CLAUDE.md`.

## Phase 3: recording tooling

- [ ] **3a. Pick receivers in groups per band** in `val.py`: N = 3–4 audio receivers per band (Kiwis, plus
  OpenWebRX if 1d allows), each ≥ 50 km apart, within about 1,500 km, with a known location (≥ 2 decimals,
  checked against `grid=`/`rl`, ignoring `RF82CI`). An OpenWebRX instance and a Kiwi within 50 km count as one
  site.
  - r04 found only 1–3 Kiwi candidates per band in Asia/Oceania. Check the OpenWebRX counts from 1a there
    before planning runs for those regions.
- [ ] **3b. A receiverbook snapshot tool** (the flatten recipe is in `CLAUDE.md`), keeping KiwiSDR and OpenWebRX
  entries. Save the snapshot with the run.
- [ ] **3c. Where the new set lives**: recorded into `runs/rNN/`, with their own manifests, next to runs 1–4
  until 6c. **Ask before `git add`/pushing any `runs/rNN` data**: storage may move off Git LFS (user,
  2026-11-15).
  - `val.py probe-fresh` only excludes `run<digits>/` folders, so teach it the `runs/rNN/` pattern too.
- [ ] **3e. OpenWebRX decode streams as spot-only confirmers**: during each run, open one decode session on every
  suitable OpenWebRX instance (FT8 on the run's bands, real time per 1c, the free-client rule) that isn't one
  of the run's audio receivers. Audio sessions keep priority. Save each instance's decodes with its callsign,
  location and session time.
  - *Done when* a dry run (3d) has decode streams from at least the number of instances 1a says are available on
    those bands (aim ≥ 10), and `xconf-strict` uses them.
- [ ] **3d. A dry run**: one 30-minute run with 2 bands × 3 receivers. *Done when* it passes the acceptance
  rules in `CLAUDE.md` (jt9 `unconf` ≤ ~0.1 %, `slot` ≥ ~70 %, confirmed ≥ ~85 % on 3+ receiver bands).

## Phase 4: recording campaign (5–6 runs)

Fill in the date, bands, regions and receivers as each run is recorded. Rotate so the whole set covers 160–10 m,
every continent, and day, dawn/dusk and night. r02's two Kiwi bands count if they pass 2f; the bands r01–r03 lost
(40 m, 80 m, 20 m, 10 m) still need a run of their own.

| # | UTC start | Bands | Regions | Receivers | Slots | Passed? |
|---|---|---|---|---|---|---|
| r02 | 2026-11-15 ~11:52 | 15 m, 17 m (Kiwi only) | EU | 3 + 3 Kiwis | | [ ] (2f) |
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
  (sources/credits from `selection.json`, including the OpenWebRX confirmers' operators, the confirmation tiers,
  the set sizes). Where the data is stored needs the user's go-ahead (3c).
- [ ] **6b. ft8-nn sync**: archive the runs in `collect/runs/`, update `docs/data-collection.md`, point
  `compare_decoders.py` at the new sets.
- [ ] **6c. Delete runs 1–4** (decision 1). This is the **last** step, after 6a and 6b, when the new set
  works end to end.
  1. Tag the last commit that has them: `git tag -a v1-runs1-4 -m "runs 1-4, replaced by the new set"`. Push
     the tag (with the user's go-ahead). Never rewrite history or run `git lfs prune`: the LFS objects stay on
     the remote, retrievable from the tag.
  2. Delete these in a normal commit:
     - `recordings/`, `pskr_spots.jsonl.xz`, `MANIFEST.sha256`, `selection.json`, `session.json`, `record.log`,
       `probe.log`, `verify_jt9.log`
     - `run2/`, `run3/`, `run4/`, `run2_probe.log`, `run3_probe.log`, `run4_probe.log`
     - **Keep** `receivers.json` only if the new set used it; otherwise replace it with the new snapshot.
  3. Update the README and `CLAUDE.md` (layout, restore command) to describe only the new set, and say how to
     get the old one (`git checkout v1-runs1-4`).
  4. **ft8-nn**:
     - Bump the submodule.
     - Update everything that reads `run1`–`run4` paths: `collect/verify.py` defaults, `tools/ab_run2.sh`,
       `tools/validate_full.sh`, `tools/compare_decoders.py --runs`, `bench/` scripts.
     - Keep `collect/runs/val1..val4/` as the archive of what old results were measured on.
     - Its `STATUS.md` and `docs/` numbers refer to the old set; mark them as such rather than deleting them.
- [ ] **6d. Commit and push**, only when the user asks.

## Open questions for the user

- **Exclude runs 1–4's receiver sites from the new set?** ft8-nn was tuned against runs 2–4 (the A/B loop),
  so their sites aren't unseen. Recommended: yes, the same as training sites (affects 3a).
- **Python 3.14 build:** asdf has only the free-threaded `3.14.2t`. Install a normal 3.14.x, or accept `t`
  (affects 1g).
