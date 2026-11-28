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

Status at hand-off: **2026-11-17**. **Phases 0–3 are done**, except 2e's decoder runs, which belong on the mini.
- Phase 1: OpenWebRX decode streams are live, real-time confirmers (2 Hz / 0.1 s agreement with a Kiwi), and
  `val.py record` runs them next to the Kiwis. Python is 3.14.2t.
- Phase 2: `verify.py` has the 50 km rule, `xconf`, `xconf-strict` / `unconfirmable` (`--others`), `--set` and
  `--pool-tags`, with unit tests in `tests/`. `kiwi.py` times slots with the Kiwi's real sample rate and
  zero-fills dropped packets (Kiwi DT drifted up to ~2 s in runs 3–4).
- r02 15 m and 17 m pass the acceptance rules on their Kiwis alone (2f): the campaign's first 2 bands.
- Phase 3: `scheduled_run2.sh` plans, records, decodes and scores a run unattended. r07 (Europe, 40 m + 80 m,
  24 OpenWebRX confirmers) passed the dry run (3d, 3e). r06 (North America) found only one band with 3 Kiwis.
- Phase 4 done (2026-11-20, 4a): r06–r14 passed, 5,733 slots, every band 160–10 m and every continent (Africa via
  Fuerteventura). Next: Phase 5. `runs/` stays untracked (3c).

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
6. **OpenWebRX: never change a profile** (2026-11-16). Open a decode session only on an instance where one of
   its SDRs is already on the run's band. Never send `selectprofile`. Keep the session to the run's length.
7. **Exclude runs 1–4's receiver sites from the new set** (2026-11-17), the same as training-set sites: ft8-nn
   was tuned against runs 2–4, so their sites aren't unseen (step 3a).
8. **Python 3.14 is asdf's free-threaded `3.14.2t`** (2026-11-17; step 1g). No separate 3.14 install.
9. **The dry runs r06 and r07 count towards the campaign** (2026-11-17). r05 is decided in Phase 5.
10. **`unconf` acceptance is judged per slot**, not as a share of decodes (2026-11-17). A run passes if:
    - its jt9 false decodes per receiver-slot are comparable to runs 2–4 (0.014);
    - its `unconf` texts are visibly random, i.e. no real station is missing from the spots.
    Sparse bands make the per-decode share rise on their own (r06: 0.24 % of decodes, 0.025 per slot).
11. **Phase 4 runs may be scheduled unattended, overnight included** (2026-11-17). Continents too thin for
    3-Kiwi groups (AS, OC, SA, AF) get `RELAX_REGION` groups of 1–2 Kiwis, confirmed by spots and OpenWebRX only.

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

- [x] **1a. Find the OpenWebRX instances that decode FT8.** The 2026-11-04 `receivers.json` has 425 OpenWebRX
  entries (`type == "OpenWebRX"`); take a fresh snapshot (3b recipe).
  - For each, check that it's online and which bands its profiles cover, and whether FT8 decoding is available
    (the mode list the server sends on connect; needs WSJT-X on the server). Note OpenWebRX vs OpenWebRX+
    (`version`).
  - From `/status.json`, **keep only** location, version, profiles/bands and user counts. Drop admin e-mail and
    anything else personal.
  - Record the free-client rule each instance allows (we must leave ≥ 2 free).
  - *Done when* the counts are written here: instances with FT8, per band and per continent, and how many pass
    the free-client rule. These counts set the target in 3e.
  - **Done 2026-11-16, 18:43 UTC.** The survey used only `/status.json` and `/metrics.json` (no client session;
    see `CLAUDE.md`, OpenWebRX), in two passes 3 min apart. The snapshot is from `tools/receiverbook.py`:
    1,245 sites, 1,264 receivers, 432 OpenWebRX. The survey script is a scratch prototype; fold it into 3a/3e.
    - 425 online, 415 serve `/metrics.json`. Versions: 412 OpenWebRX+ (`v1.2.1xx`; 151 on `v1.2.130`), 13
      upstream (`v1.2.2`).
    - **jt9 proven** (an FT8 decode counter exists) **+ a profile covering an FT8 dial + `max_clients − users`
      ≥ 3: 165 instances.** EU 121, NA 17, SA 15, AS 8, OC 3, AF 1. Without the jt9 proof, 277 pass the
      profile and free-client tests.
    - Per band (same filter): 160 m 113, 80 m 126, 60 m 93, 40 m 146, 30 m 105, 20 m 130, 17 m 104,
      15 m 110, 12 m 96, 10 m 133. Outside Europe it's at most 15 per band (NA), and Asia/Oceania have only 3–8
      and 1–3, the same gap as the Kiwis (r04).
    - **Live FT8 right now** (counter rose in 3 min): 43 instances, 39 of them uploading to PSK Reporter.
      They're mostly background decoders, so their grid messages are already in our PSK Reporter capture.
      By band: 40 m and 20 m 15 each, 80 m 11, 30 m 8, 10 m 5, 160 m 4, 60 m 3, 17 m 2, 15 m 1, 12 m 0.
    - Users at survey time: 200 instances had 0, 93 had 1, 44 had 2. `max_clients` is mostly 20/10/5/4/15/3.
    - **Caveat**: a profile covering a band doesn't mean the SDR is on it, and decision 6 forbids switching.
      So the realistic pool per run is close to the **live** count: the instances whose SDR is already on the
      band (43 at 18:43 UTC, mostly 40/20/80 m), plus idle SDRs that happen to sit on the band. 3e must
      measure it per run, from `/metrics.json` and the `config` reply.
- [x] **1b. Read the protocol from the source** (the encoder, not the comments; see Gotchas in `CLAUDE.md`).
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
  - **Done 2026-11-16**: `CLAUDE.md`, "OpenWebRX (real-time confirmers)". It covers OpenWebRX+ `58fc249` and
    upstream `640c5b0`, which parse decodes identically. What it means for later steps:
    - **Real time in principle**: one jt9 run per 15 s slot, cut on the server's clock. The decode names its slot
      (HHMMSS). `dt` is 0.1 s and `freq` is absolute Hz. A full decode queue drops slots silently. 1c measures
      the latency.
    - **A-priori markers are stripped** (column slice). jt9 there runs with no MyCall, and in runs 2–4 all
      1,886 a-priori decodes were `CQ …` (7.9 % of CQs). **Rule: an OpenWebRX decode never confirms a `CQ …`
      message** (that's 27.6 % of messages), and `K1ABC` stays excluded. Written into the tiers.
    - **Decoding runs per client** (our session starts its own jt9 on the operator's CPU), and a band change is
      a **profile switch for the whole SDR**, which decision 6 rules out. While we're attached, the operator's
      profile schedule is frozen, so keep sessions short.
    - **1d is very likely "no"**: the audio is ADPCM by default (server-set; the client can't change it), and
      its frames have no timestamps. Still to check: how many instances set `audio_compression: none`.
    - **The instance's own PSK Reporter uploads**: every slot, but only messages with a grid, batched every
      5–5.5 min. The upload callsign isn't public, so match by `rl`.
    - The **map** WebSocket uses no client slot and gives callsign/band/time for grid messages: a session-free
      "sender heard" source, but not usable for `xconf-strict`.
    - Bot ban: ≥ 10 s between connects and between profile changes, or risk a 12 h IP ban.
- [x] **1c. Prototype `tools/openwebrx.py`** (stdlib, Python 3.14): connect, tune, select FT8, and write the
  instance's decodes to `owrx_decodes.jsonl` with our receive time. Keep the `ft8-recorder` ident/user agent.
  Test for 150 s against a Kiwi on the same band at the same time, decoded by our jt9.
  - Match by (slot, normalised message); measure Δf after both offsets and ΔDT after each side's median offset.
  - *Done when* the test shows the decodes are **real time**: every slot of the session produces decodes (or
    is genuinely empty), each decode arrives within ~30 s of its slot's end and names its slot, and our jt9 and
    the instance agree on most strong signals. Write the overlap, Δf, ΔDT and latency here.
  - **Done 2026-11-16, 19:03–19:08 UTC, 40 m.** `tools/openwebrx.py decodes` on `sdr.s59ekl.si` (Velenje,
    upstream `v1.2.2`, SDR already on 40 m, 0 of 10 users, no profile change) against the Kiwi
    `77.119.233.129` (128 km away, 1 of 8 channels in use), decoded by our jt9 3.0.2. 4 min, 15 slots.
    - **Real time: yes.** All 15 slots produced decodes (20–34 each; the Kiwi got 36–49), and every decode named
      its slot. Each slot arrives as **one burst** (OpenWebRX parses jt9's output after it exits), **19–44 s
      after the slot ends**: median 27.5 s, p90 43 s, 43 % after 30 s. That's slower than the ~30 s target,
      but it doesn't matter, since we match offline by slot. **Keep each session open ≥ 60 s past the last
      slot.**
    - **Overlap**: 351 identical (slot, message) pairs, 86 % of the instance's 406 decodes and 55 % of the
      Kiwi's 643. That's reception, not the decode path: the instance's own decodes ≥ −5 / −10 / −15 dB were
      found by the Kiwi 88 / 87 / 87 %. The instance's 55 unmatched decodes are ordinary QSO texts (median
      −12 dB) that the Kiwi didn't hear.
    - **Δf** (OpenWebRX − Kiwi): median −353 Hz (the Kiwi's tuning offset). After removing it, every pair is
      within **2 Hz** (p50 0, p99 1).
    - **ΔDT**: median 0.00 s. After removing it, every pair is within **0.1 s** (p50 0.00, p90 0.10), jt9's
      resolution.
    - So an OpenWebRX stream can carry `xconf-strict` with Kiwi-grade tolerances. 2b-strict sets the final
      numbers from more pairs. No `K1ABC`; 108 of 406 decodes are `CQ …` (not usable as confirmers).
- [x] **1d. Decide whether to record OpenWebRX audio too.** Only if the audio is lossless (or the loss is shown
  not to change jt9's decodes on a test) and slot timing is measurable.
  - *Done when* the decision and its measurement are written here. If no: OpenWebRX is confirmer-only, and all
    recorded audio comes from Kiwis.
  - **Decided 2026-11-16: no, OpenWebRX is confirmer-only; all recorded audio comes from Kiwis.** The audio is
    ADPCM unless the operator sets `audio_compression: none`; the client can't ask for it. The 1c instance
    sent `adpcm`. The `0x02` audio frames carry no timestamp, so slot timing would rest on packet arrival
    alone. And decision 6 already limits us to instances that happen to be on the band. I didn't survey how
    many instances run uncompressed, which needs one session each; revisit only if Kiwis run short in a
    region.
- [x] **1e. Check the timing of a 10-minute session** (and of the audio, if 1d says yes): no gaps, no skipped
  slots, decode latency stable.
  - *Done when* the numbers are written here and the instance's DT median agrees with a Kiwi on the same band
    within 0.1 s (after offsets), or the real spread is recorded.
  - **Done 2026-11-17, 12:06–12:17 UTC, 20 m.** `openwebrx.db0nmb.de` (OpenWebRX+ `v1.2.130`, 1 of 20 users,
    found live by a session-free `/metrics.json` scan) against the Kiwi `kiwi-dg0jbd.stbach.de` (112 km,
    0 of 8 channels in use), decoded by our jt9. 40 Kiwi slots.
    - **Attach without retuning works**: the instance's default SDR was on 70 cm; `setsdr` found its second SDR
      already on 20 m (centre 14.175 MHz, 384 kS/s). This instance sends `audio_compression: none`.
    - **No gaps**: every slot from the first full one after the session started had decodes (the one slot
      missed had begun 11 s before `start`).
    - **Latency stable**: first decode 5.4–16.7 s after the slot end (median 11.5, p90 14.7, sd 3.4, no trend);
      each slot's burst spans ≤ 0.31 s. The 1c instance took 19–44 s, so latency is per instance (CPU and
      queue); the ≥ 60 s tail rule stays.
    - **Overlap**: 662 matched pairs, 89 % of the Kiwi's decodes and 53 % of the instance's (1,375 vs 769:
      here the instance hears more).
    - **Δf** median +8 Hz; after removing it, every pair within **2 Hz** (p50 0, p99 1).
    - **ΔDT** median +0.10 s; after removing it, every pair within **0.10 s**. Done-when met.
    - **But ΔDT drifts, and it's the Kiwi**: matched ΔDT goes 0.0 → 0.1 → 0.2 s over the 10 min, the Kiwi's
      own median DT falls 0.20 → 0.10, the instance's stays at 0.2–0.3. That Kiwi reports
      `sample_rate=11998.970141` (−86 ppm), and `kiwi.record_slots` times slots as samples ÷ 12,000, so its
      slot boundaries fall later and later: ~0.05 s per 10 min, ~0.15 s by the end of a 30-minute run. 1f
      measures the slope over 35 min. Consequences: `kiwi.py` should time slots with the Kiwi's reported rate
      (3a), and 2b-strict must fit DT offsets per block or as a slope, not one per receiver (runs 1–4 have the
      drift baked in).
    - 443 of 1,375 instance decodes are `CQ …` (32 %); no `K1ABC`.
    - Fixed on the way: the first connect was refused as "FT8 not available" because `decodes` waited a fixed
      4 s for the `modes` list; it now waits for `modes`, `config` and `profiles` (up to 16 s), and after
      `setsdr` waits for the new `config`.
- [x] **1f. Reliability**: reconnect and retry (copy `kiwi.record_slots`' backoff), respect session limits and
  the inactivity timeout, back off on "full" or busy.
  - *Done when* a 35-minute session survives a forced disconnect, losing only the slots that were actually
    missed.
  - **Done 2026-11-17, 12:18–12:54 UTC, 20 m**, same pair as 1e (`openwebrx.db0nmb.de` vs
    `kiwi-dg0jbd.stbach.de`), 139 Kiwi slots. At 12:33:00 the test cut our socket (`shutdown`), standing in for a
    network drop.
    - `decodes` now reconnects: 15 s after a drop, doubling to 120 s (≥ 10 s between connects, the bot ban),
      reset after a session that lasted > 1 min. "Too many clients" / too few free: retry every 120 s. A ban, a
      missing decoder, or an SDR no longer on the band (`OffBand`) stops it for good. Offline tests of all six
      paths pass.
    - **It survived**: `BrokenPipeError` at 12:33:00, FT8 running again at 12:33:24 (15 s backoff + 9 s to
      connect, attach with `setsdr` and start); `users_before` 0, so the server had already dropped the old
      session. 4,814 decodes over 2 sessions.
    - **Lost: the 3 slots that were actually missed**, 12:32:45 (its decodes were due after the cut),
      12:33:00 and 12:33:15 (under way before the new session started). Plus **12:51:45**, which the
      instance itself didn't deliver: its latency rose from ~12 s to 21–30 s in the last 6 min, and its
      `/metrics.json` shows 9 decode-queue overflows since restart. `decodes` now logs that counter
      (session-free) at each start and at the end, so later gaps can be attributed.
    - Latency 5.0–30.2 s (median 11.6, p90 16.6); Δf all within 2 Hz of +8 Hz.
    - **Kiwi drift confirmed**: matched ΔDT rises 0.1 → 0.2 → 0.3 s over 35 min (~0.2 s), as predicted from
      the Kiwi's −86 ppm (0.18 s). So whole-session ΔDT spread is 0.3 s (p90 0.2) with the old `kiwi.py`.
    - **2 `K1ABC` decodes** from the instance (1c and 1e had none): the `K1ABC` exclusion applies to OpenWebRX
      streams too. 1,441 of 4,814 are `CQ …` (30 %).
- [x] **1g. Integrate**: `val.py record` drives the Kiwis (audio) and the OpenWebRX decode streams side by side,
  with one shared PSK Reporter capture. Per-instance `meta.json` gets `type`, `grid` (if known), `version`,
  `callsign`, `lat`/`lon` and the bands; nothing personal.
  - **Python 3.14 is decided**: bump `.tool-versions` to asdf's `3.14.2t` (decision 8, free-threaded).
  - *Done when* every tool runs on it, and the restore and re-derive checks for run 4 still match byte for byte
    (`CLAUDE.md`, common tasks).
  - **Done 2026-11-17** (on the M1). `.tool-versions` is `python 3.14.2t`; `python3` in the repo is 3.14.2 with
    the GIL off.
    - **Integration**: `val.py probe-owrx` runs `openwebrx.scan` (session-free; `/status.json` once,
      `/metrics.json` twice 120 s apart) and writes the live instances on the selection's bands into
      `selection.json` as `confirmers`, one per host. `val.py record` opens them `OWRX_LEAD_S` = 30 s before
      the first slot and closes them `OWRX_TAIL_S` = 70 s after the last, into `<run>/confirmers/NN_<band>_<host>/`
      (`meta.json`, `owrx_decodes.jsonl`, `owrx_session.jsonl`), next to the Kiwis and one PSK Reporter
      capture. Kiwis now connect 10 s before `start`, and write `kiwi_info.json` (reported `sample_rate`,
      limits). Runs without confirmers write the same `session.json` as before.
    - **Live test**, 13:04–13:20 UTC, 20 m, `MINUTES=3`, on 3.14t: the scan found **14 confirmers** (13 EU,
      1 SA); all 14 started on an SDR already on 20 m. One stopped when its own schedule moved the SDR to
      27 MHz (`OffBand`, as designed); one reconnected after the server closed it. Kiwi 12/12 slots; 81,257
      spots.
    - **Coverage**: of our jt9's 153 non-CQ decodes on the Kiwi, **88 % were decoded by ≥ 1 confirmer and 69 %
      by ≥ 2** (all confirmers ≥ 194 km away); 85 % / 62 % at ≤ −15 dB. Per confirmer, Δf after its median
      stayed within 1–2 Hz and ΔDT p90 within 0.1 s, except: one 870 Hz off-tune (spread 5 Hz), one
      overloaded instance (317 queue overflows in 4 min, ΔDT p90 0.6 s, only 4 of 12 slots), and one with
      5 decodes and no matches. So use the overflow delta as a quality flag (2b-strict).
    - **Every tool runs on 3.14t**: `kiwi`, `pskr`, `val` (`probe-owrx`, `record`, `decode`), `openwebrx`,
      `verify`, `datarepo` (`unpack` of run 4; `pack` → `unpack` of the test run, 17/17), `receiverbook`
      (1,244 sites). `scheduled_run.sh` calls `python3`, which is now 3.14t.
    - **Run 4 on 3.14t**: restore 1,838/1,838 manifest files OK; the 15 joined WAVs and 15 tier files are
      identical; the rebuilt manifest differs only in **2 `decodes.txt`** (one decode at −17 dB/1175 Hz
      instead of −19/1174, one line order within a slot). **That's jt9 on the M1, not Python**: 3.12.14 on
      the M1 gives byte-identical output to 3.14t for both receivers, and both differ from the stored files
      made on the mini. For a fully byte-for-byte check, re-run `val.py decode` on run 4 on the mini.
- [x] **1h. Retire UberSDR.** Do this **right after 1b** (user, 2026-11-16), so the OpenWebRX facts replace the
  UberSDR text in one edit; it's listed here only to keep the numbering. Remove `tools/ubersdr.py` (normal commit), and in `CLAUDE.md` replace the UberSDR
  section and every UberSDR mention (tools table, environment, tiers, recording rules, privacy) with OpenWebRX,
  keeping one short paragraph on why UberSDR was dropped.
  - **Done 2026-11-16**: `tools/ubersdr.py` removed (`git rm`); `CLAUDE.md` rules, tools, environment, tiers,
    recording rules and the protocol section switched to OpenWebRX. The UberSDR protocol notes stay
    retrievable at `77884a7`. `runs/r01`–`r03` still hold UberSDR data; 2f handles that.

## Phase 2: scoring tooling (`verify.py`)

- [x] **2a. The 50 km rule for `slot`**: ignore reporters within 50 km of the receiver, using their `rl`;
  reporters with no locator count as far away.
  - *Done when* runs 1–4 lose exactly the 64 confirmations measured in Phase 0. That measurement used
    `verify.py`'s own matching (`freq_offset`, `same_slot`, `FREQ_TOL`). It counted a `slot` decode as
    "near only" when every matching reporter had an `rl` locator whose centre was ≤ 50 km from the receiver's
    `meta.json` lat/lon. Reporters with no locator counted as far away.
  - **Done 2026-11-17.** `verify.py --near-km` (default 50; `0` = any reporter, the old behaviour). A reporter's
    position is its `rl` locator's centre (2–10 characters; 99 % of run 4's spots have 6–10); no or invalid
    locator = far. A `slot` match only from near reporters falls through to `active`/`unconf`, and the count
    is printed.
    - Runs 1–4: **64 lose `slot`** (run 1: 27, run 2: 5, run 3: 6, run 4: 26), exactly the Phase 0 number.
      All 64 become `active`; none `unconf`.
    - `--near-km 0` reproduces every stored `verified_jt9.tsv` of runs 1–4 byte for byte.
    - `slot` rates with the rule: run 1 78.2 %, run 2 75.1 %, run 3 77.3 %, run 4 74.7 %.
- [x] **2b. The `xconf` tier**, as defined in `CLAUDE.md`:
  - same band, ≥ 50 km apart, ±50 Hz after both offsets, similar DT, same normalised text
  - no a-priori confirmer, nothing addressed to an OpenWebRX instance's own callsign or `K1ABC`
  - any decoder at either end; OpenWebRX decode streams (`owrx_decodes.jsonl`) also usable as confirmers
  - one confirmer per station: an OpenWebRX instance's stream and its own PSK Reporter uploads count once
  - *Done when*, on runs 1+2, 3 and 4, it gives about 70 % cross-confirmed and 92.0 % confirmed (`slot` or
    `xconf`), with 0 `unconf` cross-confirmed.
  - **Done 2026-11-17.** `verify.py` scores `xconf` by default (`--xconf on|off`; `--xconf-from RUN_DIR`,
    repeatable, for runs recorded at the same time). Tier order: `slot` > `xconf` > `active` > `repeat` >
    `unconf`; `n/a` stays `n/a`. The TSV gets an `xconf_n` column: how many other receivers decoded the same
    message, whatever the tier.
    - **Confirmers**: every receiver of the run (and of `--xconf-from` runs), from its jt9 `decodes.txt`,
      without a-priori lines (`a1`–`a7`/`?`) and `K1ABC`; plus OpenWebRX streams in `<run>/confirmers/`,
      without `CQ …` and `K1ABC`. Each receiver's frequency offset is estimated against its own run's spots
      (`freq_offset`), so the ±50 Hz test is after both offsets. A confirmer must be ≥ 50 km away, with known
      positions at both ends. DT: within 0.5 s of that receiver pair's median DT difference.
    - **Text**: normalised; a resolved `<CALL>` is `CALL`; an unresolved `<...>` matches any word in its place.
    - **Runs 1+2, 3 and 4** (in slots where a receiver ≥ 50 km away on the same band was listening):
      **95,068 checkable decodes, exactly Phase 0's count**; `slot` 76.7 % (Phase 0: 76.7 %);
      **cross-confirmed 69.1 %** (Phase 0, slot + sender only: 70 %); **confirmed 91.9 %** (Phase 0: 92.0 %);
      **0 `unconf` cross-confirmed**. Per run: 81.9 / 72.7 / 77.2 / 53.7 % cross-confirmed, 96.1 / 92.1 /
      94.1 / 87.6 % confirmed (run 4's 10 m pair is the weak spot, as in Phase 0).
    - DT is compared with the pair's median **over a 6-minute window** (2b-strict found Kiwis drifting up to
      2 s in a run). With one median per pair over the whole run it was 67.9 % / 91.6 %; on run 4, relaxing
      every matching rule gave only 54.6 % against the windowed 53.7 %.
    - `--near-km 0 --xconf off` still reproduces every stored `verified_jt9.tsv` of runs 1–4 byte for byte.
    - Not implemented: "one confirmer per station" (an OpenWebRX instance's stream and its own PSK Reporter
      uploads). We can't link them, because the upload callsign isn't public; it only matters for counting
      confirmers, not for the tier. "Addressed to the instance's own callsign" is moot: OpenWebRX runs jt9
      without a MyCall.
- [x] **2b-strict. Measure the tolerances for `xconf-strict`** on runs 1+2, 3 and 4, from jt9 pairs of the same
  message in the same slot on two receivers ≥ 50 km apart.
  - Measure the spread of Δf (after both receivers' frequency offsets) and ΔDT (after each receiver's median
    DT offset; estimate that the same way as `freq_offset`).
  - Set the tolerances at about the 99th percentile. Expect a few Hz and a few tenths of a second; write the
    real numbers here.
  - For OpenWebRX stream confirmers, measure their own Δf/ΔDT spread from the dry run (3d) the same way, with a
    per-instance DT offset (their clock is the server's). Use DT only if 1e shows it's precise enough.
    - 1e/1f/1g (2026-11-17): it is (all pairs within 0.1 s of the instance's median, p90). But **Kiwi DT drifts**
      with the Kiwi's clock (−86 ppm gave ~0.2 s over 35 min), and runs 1–4 were recorded with that drift.
      Estimate Kiwi DT offsets **per block or as a linear fit over the run**, not one per receiver.
    - Flag OpenWebRX instances whose `queue_overflow` rose during the session (1g: one rose by 317 and had
      ΔDT p90 0.6 s); drop them or widen their DT tolerance.
    - **r07 (2026-11-17), 69 Kiwi–instance pairs, 58,762 matched non-CQ messages** (pair median Δf, 6-min median
      ΔDT, as for Kiwi pairs; scratch script, not a tool):
      - |Δf| p50/p90/p99: 0/1/2 Hz; 99.9 % within 4 Hz.
      - |ΔDT| p90/p95/p99: 0.1/0.2/0.4 s; 98.1 % within 0.2 s. The tail is mostly one instance: `sdr.22dx.ru` has
        34.8 % beyond 0.2 s, the next ones 4.2 % (the two `maarssen.nl` instances), and 16 of 24 have none.
      - So **the Kiwi-pair tolerances (4 Hz, 0.2 s) suit OpenWebRX streams too**. A jittery instance just confirms
        less, which errs the safe way.
      - `queue_overflow` rose on 9 of 24 instances (by 5 to 2,153), and none of those is a jittery one. So it isn't
        a DT-quality flag: no instance is dropped for it.
  - Then implement `xconf-strict` in `verify.py`. Use it for decodes no other decoder found on our receiver, and
    add the `unconfirmable` bucket (`CLAUDE.md` tiers 4 and 6).
  - *Done when* the tolerances are written down and the tier runs on runs 1–4. jt9 has few exclusives, so check
    with JTDX/ft8-nn outputs if available (ft8-nn `data/val/`, probably only on the mini).
  - **Done 2026-11-17.** Pairs: jt9 decodes of the same message in the same slot, on two receivers ≥ 50 km apart,
    within ±50 Hz (runs 1+2: 12 pairs, 23,978 matches; run 3: 8, 10,836; run 4: 11, 10,346):

    | | runs 1+2 | run 3 | run 4 |
    |---|---|---|---|
    | \|Δf\| after both spot-based offsets, p90 / p99 | 17 / 18 Hz | 30 / 34 Hz | 9 / 12 Hz |
    | \|Δf\| after the pair's median, p99 / p99.9 / max | 2 / 3 / 6 Hz | 2 / 3 / 4 Hz | 4 / 4 / 5 Hz |
    | \|ΔDT\| after the pair's median, p90 / p99 / max | 0.1 / 0.2 / 0.2 s | 0.1 / 0.6 / 1.6 s | 0.4 / 0.9 / 1.4 s |
    | \|ΔDT\| after 2-min block medians, p99 / p99.9 / max | 0.1 / 0.2 / 0.2 s | 0.2 / 0.3 / 1.6 s | 0.2 / 0.4 / 0.5 s |
    | \|ΔDT\| after a linear fit, p99 / max | 0.10 / 0.14 s | 0.15 / 1.63 s | 0.33 / 0.48 s |

    - **Frequency**: spot-based offsets are only good to ~10–30 Hz (fine for ±50 Hz, useless for strict); a
      per-pair offset brings 99 % within 2–4 Hz. **`STRICT_F_TOL` = 4 Hz** around the (decoder, confirmer)
      pair's median.
    - **DT drifts, and in steps**: 2-min blocks beat a linear fit. Two Kiwis moved ~2 s in a run (run 4
      n9azz, ~0.2 s per 2 min in steps; run 3 hirokinet, 2.2 s in 10 min). That's lost audio packets:
      `kiwi.py` counted samples and never noticed a dropped packet (a healthy Kiwi's SND sequence number rises
      by exactly 1 per 512-sample packet: dg0jbd, 4,206 packets in 179 s, no gaps). **`STRICT_DT_TOL` =
      0.2 s** around the pair's median over a 6-min window (blocks b−1..b+1; whole run if < 5 matches).
    - **`kiwi.py` now zero-fills dropped packets** from the sequence number and logs each fill in
      `kiwi_info.json` `gaps`; tested offline with packets dropped at known points (14/14 slots aligned).
      `verify.py` skips strict matches in slots with zero-filled gaps on either side.
    - **Implemented**: `verify.py --others TAG[,TAG]` marks a decode *exclusive* when none of those decoders
      on the same receiver has the same message in the slot; an exclusive decode is `xconf-strict` or
      `unconfirmable` (its normal tier in `base_tier`). The loose `xconf` DT check now uses the same 6-min
      window, so strict ⊂ loose.
    - **Check with two real decoders** (ft8_lib `9fec6ca`, built in the scratchpad; ft8-nn and JTDX outputs
      aren't on the M1):
      - jt9 scored, `--others ft8lib`: 48,341 jt9 exclusives; in slots with a partner listening, **25,366 of
        42,131 (60.2 %) xconf-strict** (75.7 / 62.8 / 68.7 / 43.5 % per run). **All 75 exclusive `unconf`
        decodes stayed `unconfirmable`.** Strict drops 41 of ~5,800 loose-`xconf` exclusives (0.7 %).
        (Numbers after 2d's float fix; before it, 60.1 %.)
      - ft8_lib scored, `--others jt9`: 164 exclusives, 69 `xconf-strict`, 95 `unconfirmable`, all of them
        `slot` or `active` underneath; none `unconf`.
    - To do in 2e: repeat with ft8-nn and JTDX outputs (on the mini), the decoders with the most exclusives.
- [x] **2c. `--set sets/<name>.txt`**: score only the listed blocks; lead-in slots are decoded but not scored.
  - **Done 2026-11-17.** Format: one block per line, `RUN RECEIVER FIRST_SLOT` (RUN relative to the repo root,
    e.g. `run4`, `runs/r05`; FIRST_SLOT the first scored slot); `#` comments, the seed line first. A block is
    8 scored slots; the 2 before are lead-in. `verify.py --set FILE [--run NAME]` scores only those slots of
    this run's receivers and writes `verified_<tag>_<set>.tsv`.
    - Confirmers aren't limited to the set (spots, other receivers, any slot). The frequency offset comes from
      the receiver's full jt9 `decodes.txt`, since a block alone may have too few matches.
    - Errors for a receiver not in the run and a slot off the 15 s grid; a warning for scored slots that were
      never recorded (a block past the end of the run).
    - Check: a 4-block set on run 4 (one block at the run's first slot, plus a run 3 line that's ignored)
      gives 921 rows, **identical to the full run's rows for those slots**.
- [x] **2d. Unit tests** for the tier logic on small hand-made inputs: same text, hashed calls, two messages
  from one sender in a slot, a-priori markers, the 50 km boundary, the `xconf-strict` tolerance edges, an
  OpenWebRX instance counted once across its stream and its PSK Reporter uploads.
  - **Done 2026-11-17.** `tests/test_verify.py` (stdlib `unittest`; `python3 -m unittest discover tests`,
    0.07 s): 25 tests on hand-made runs (receivers, decodes, spots, OpenWebRX streams in a temp folder). Locator
    centres, distances, senders, a-priori markers (`a1`, `?`, `? a1`), hashed calls, two messages from one
    sender, the 50 km boundary (49.9 / 50.1 km), no-locator reporters, `--near-km 0`, ±50 Hz and DT 0.5 s
    edges, a-priori and `K1ABC` confirmers, OpenWebRX never confirming CQ, `--xconf-from`, strict 4 Hz /
    0.2 s edges, `slot` not rescuing an exclusive, zero-filled gap slots, the 6-min window following drift,
    `--set` lead-in and bad lines.
    - **Bug found**: DT differences on a tolerance edge were decided by float rounding (0.8 − 0.5 =
      0.30000000000000004 > 0.1 + 0.2). The `xconf` and `xconf-strict` comparisons now allow 1e-6; the legacy
      `slot` comparison is unchanged, so runs 1–4 still reproduce. Effect on runs 1–4: +2 `xconf`, +27
      `xconf-strict` (2b-strict numbers updated).
    - Skipped, with the reason in the test: "an OpenWebRX instance counted once across its stream and its
      PSK Reporter uploads" (not implemented, 2b).
- [ ] **2e. Decode every recorded SDR with all four decoders**, ft8-nn included. Other receivers' ft8-nn
  decodes are what can confirm ft8-nn's weak exclusive decodes.
  - Also run each decoder on an **all-zero slot**. If it produces any decode, that decode could repeat across
    receivers with zero-filled gaps, so exclude gap slots from confirmation.
  - 2026-11-17 (partly done, on the M1):
    - **All-zero slot**: jt9 (raw, before the `K1ABC` filter), ft8_lib (`9fec6ca`) and ft8-nn (`models/v3`,
      `bench/run_real.py`, two consecutive zero slots so the context stage runs) give **no decodes**. JTDX
      isn't built on the M1: check it on the mini. `verify.py` excludes gap slots from strict confirmation
      anyway (2b-strict).
    - **The pool takes any decoder**: `verify.py --pool-tags jt9,ft8nn,jtdx,…` adds each receiver's
      `decodes_<tag>.txt` (its folder, or the `--decodes` root) to the confirmers; a receiver counts once
      whatever decoders found the message; strict offsets are per (receiver, decoder).
    - **No-a-priori for every decoder**: ft8-nn tab lines whose method is `rp…` (repeat), `…_apN` (a-priori)
      or `…_cx…` (context) are a-priori; `_er` (erasure) and `_cc` (co-channel) decode blindly and count.
      JTDX decodes marked `*` (a-priori) or `^` (ft8sd, decodes known messages) in `markers_<tag>.tsv` are
      a-priori. Read from ft8-nn `ft8nn/decoder.py` and `tools/jtdx_run.py`; tests added (27 now).
    - ft8_lib on runs 1–4 (scratchpad) adds +6 cross-confirmations in run 3 and +6 in run 4 to the jt9 pool:
      it decodes nearly a subset of jt9.
    - **Left**: run ft8-nn and JTDX over every receiver (the mini has runs 1–4 already; new runs in Phase 4),
      then `verify.py --tag nn… --others jt9,jtdx,ft8lib --pool-tags jt9,nn…,jtdx,ft8lib` to see how many of
      ft8-nn's exclusives other receivers' ft8-nn decodes confirm.
- [x] **2f. Re-score r01–r03 on their Kiwis only** (decision 5).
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
  - **Done 2026-11-17.** Before touching anything, every file of r01–r03 matched its manifest (877 / 1,245 /
    633). Then, per run:
    - **Moved aside, not deleted**, into `runs/rNN/excluded-ubersdr/`: the UberSDR receiver folders (r01: 4,
      r02: 3, r03: 3), `spotters/`, `ubersdr_instances.json`, plus `original/` copies of `selection.json`,
      `session.json` and `MANIFEST.sha256` and a `README.txt`. All 2,755 original files still match the
      original manifests at their new paths.
    - **Kiwi-only `selection.json`** (`chosen` = Kiwis, no `spotters`, a `kiwi_only` note) and
      **`session.json`** (`receivers` = the Kiwi count, no `spotters`). `bands`/`topics` are unchanged: they
      describe the spot capture (r02 still lists 10 m, which had only an UberSDR).
    - **New manifests** (the `CLAUDE.md` recipe plus `receivers.json`): r01 250, r02 741, r03 127 files; none
      under UberSDR paths; re-checked OK.
    - **Scored** with 2a/2b (`verify.py` defaults; logs in `runs/rNN/verify_kiwi_jt9.log`):

      | Run, band | Kiwis | `slot` | `xconf` | confirmed | `active` | `unconf` | Acceptance |
      |---|---|---|---|---|---|---|---|
      | r01 40 m | 1 | 81.6 % | – | 81.6 % | 18.4 % | 2 (0.04 %) | < 3 receivers |
      | r01 80 m | 1 | 73.6 % | – | 73.6 % | 26.3 % | 2 (0.08 %) | < 3 receivers |
      | **r02 15 m** | 3 | 78.7 % | 17.1 % | **95.8 %** | 4.1 % | 5 (0.04 %) | **pass** |
      | **r02 17 m** | 3 | 75.6 % | 20.8 % | **96.4 %** | 3.5 % | 7 (0.06 %) | **pass** |
      | r03 20 m | 1 | 77.5 % | – | 77.5 % | 22.5 % | 6 (0.09 %) | < 3 receivers |

      r02's six Kiwis: 85.1 % of their decodes cross-confirmed. **r02 15 m and 17 m count towards the
      campaign** (2 bands × 3 Kiwis, 2026-11-15 11:53 UTC, Europe); r01 and r03 stay as Kiwi material only.
    - The `runs/` data is still untracked (3c: ask before adding it).

## Phase 3: recording tooling

- [x] **3a. Pick receivers in groups per band** in `val.py`: N = 3–4 audio receivers per band (Kiwis, plus
  OpenWebRX if 1d allows), each ≥ 50 km apart, within about 1,500 km, with a known location (≥ 2 decimals,
  checked against `grid=`/`rl`, ignoring `RF82CI`). An OpenWebRX instance and a Kiwi within 50 km count as one
  site.
  - Exclude training-set sites **and runs 1–4's sites** (decision 7): one 0.1° site rule for both.
  - `kiwi.py` times slots with the Kiwi's reported sample rate since 2026-11-17 (1e), and `record` saves it in
    `kiwi_info.json`.
  - r04 found only 1–3 Kiwi candidates per band in Asia/Oceania. Check the OpenWebRX counts from 1a there
    before planning runs for those regions.
  - **Done 2026-11-17.** The planner that made r01–r04 was on branch `backup/new-set-attempt-1` (`7328ce8`),
    not lost: ported into `val.py` without UberSDR as `snapshot` + `plan` (Kiwi-only groups; `best_group`
    keeps every pair 50–1,500 km apart; `location_ok` needs ≥ 2 decimals and the Kiwi inside its own `grid=`
    square + 10 km; `RF82CI` rejected; one probe slot per Kiwi on a band suited to local time; `REGION`,
    `RELAX_REGION`). `plan` then adds the live OpenWebRX confirmers on the chosen bands (as `probe-owrx`).
    - Exclusions: `tools/excluded_sites.py` (restored) rebuilds `excluded_sites.json` byte-identical to the
      backup's: 63 sites (training 11 incl. run 1's, runs 2–4 9/12/15, ft8-nn val5 16). `val.py` adds every
      `runs/rNN/selection.json` at run time, so new runs don't reuse each other's sites either.
    - `tests/test_val.py`: location check (decimals, `RF82CI`, square edges), grouping distances, exclusion
      matching, continents (36 tests in all).
    - Dry run r05 planned 2 × 3 Kiwis (40 m: OE3AKB, DX.CZ, Ixworth; 20 m: IW2KPL, Eckrot, DL0073SWL) from
      89 fresh Kiwis that passed status and location checks (of 238 European sites; 40 probed), and 33
      confirmers, in 3 min (3d).
- [x] **3b. A receiverbook snapshot tool** (the flatten recipe is in `CLAUDE.md`), keeping KiwiSDR and OpenWebRX
  entries. Save the snapshot with the run.
  - 2026-11-16: `tools/receiverbook.py OUT.json [--types KiwiSDR,OpenWebRX]` exists (used for 1a). Still to do:
    call it from `val.py` and save the snapshot in the run folder.
  - **Done 2026-11-17**: `val.py snapshot` writes `<run>/receivers.json` (KiwiSDR + OpenWebRX) through it;
    `plan` and the confirmer scan read that file, and it's in the run's manifest.
- [x] **3c. Where the new set lives**: recorded into `runs/rNN/`, with their own manifests, next to runs 1–4
  until 6c. **Ask before `git add`/pushing any `runs/rNN` data**: storage may move off Git LFS (user,
  2026-11-15).
  - `val.py probe-fresh` only excludes `run<digits>/` folders, so teach it the `runs/rNN/` pattern too.
    **Done 2026-11-17**: `probe-fresh` and `plan` share `excluded_sites()` (both patterns + `excluded_sites.json`).
  - The manifest recipe in `CLAUDE.md` only lists `recordings/`; new runs also need `confirmers/` (and
    `kiwi_info.json` is already under `recordings/`). `datarepo.py pack` already xz-compresses the confirmers'
    `.jsonl` files and `unpack` restores them (checked 2026-11-17).
  - **Done 2026-11-17**: `tools/scheduled_run2.sh` (restored and ported) writes the new-run manifest (`recordings/`,
    `confirmers/`, `pskr_spots.jsonl`, `selection.json`, `session.json`, `receivers.json`); the recipe is in
    `CLAUDE.md` ("Record a run of the new set"). Storage (Git LFS or elsewhere) is still the user's call:
    nothing under `runs/` is added to Git.
  - The never-started scheduler logs `runs/r05–r07.log` were renamed `*.never-started.log`.
- [x] **3e. OpenWebRX decode streams as spot-only confirmers**: during each run, open one decode session on every
  suitable OpenWebRX instance (FT8 on the run's bands, real time per 1c, the free-client rule) that isn't one
  of the run's audio receivers. Audio sessions keep priority. Save each instance's decodes with its callsign,
  location and session time.
  - *Done when* a dry run (3d) has decode streams from at least the number of instances 1a says are available on
    those bands (aim ≥ 10), and `xconf-strict` uses them.
  - 2026-11-17 (1g): `val.py probe-owrx` and `record` do the selection and the sessions; the 1g test had 14 on
    20 m at 13 UTC. Left: excluding audio receivers' own instances if wanted, and 3d.
  - **Done 2026-11-17 (r07)**: the scan found 32 live (instance, band) pairs on 40/80 m. 27 were opened, and 24
    streamed decodes (4 of those stopped when their operator moved the SDR). 63,517 confirming decodes in all.
    - The 3 that didn't stream:
      - two had no SDR on the band when we connected (`sdrs_tried`: 21 MHz + 144.5 MHz; one RTL at 6.6 MHz whose
        edge, under `EDGE = 0.45`, stops 8 kHz short of the 40 m passband);
      - `sdr.pajadam.me` refused the WebSocket with a 302, now refused once and not retried.
    - **`xconf-strict` uses them.** With a stand-in `--others` decoder that finds nothing, every jt9 decode counts
      as exclusive. Then:
      - Kiwis alone: 81.1 % `xconf-strict` (5,108 `unconfirmable`).
      - With the 24 streams: **91.1 %** (2,409 `unconfirmable`).
      - None of the 17 `unconf` decodes gained a match.
    - Audio receivers' own OpenWebRX instances: none of r07's Kiwi sites has one, so nothing is excluded yet.
- [x] **3d. A dry run**: one 30-minute run with 2 bands × 3 receivers. *Done when* it passes the acceptance
  rules in `CLAUDE.md` (jt9 `unconf` ≤ ~0.1 % — per slot since decision 10 —, `slot` ≥ ~70 %, confirmed ≥ ~85 %
  on 3+ receiver bands).
  - **r05, 2026-11-17 16:08–16:38 UTC, Europe, 40 m + 20 m × 3 Kiwis** (`scheduled_run2.sh r05 now`, 3.14t):
    every Kiwi 120/120 slots; 33 OpenWebRX confirmers (29 stayed on band; 5 stopped when their SDR was moved,
    as designed); 446,553 spots. Whole run: `slot` **59.2 %**, confirmed 96.2 %, `unconf` 0.13 % → **fails**.
    - Cause: **PSK Reporter's MQTT feed ran 17–23 min late** for the whole session (p10 17 min; runs 1–4: median
      43–62 s), so the fixed 12-min tail stopped before the last 10 min of slots had any spots. By slot time:
      0–10 min `slot` 77.2 %, 10–20 min 76.8 %, 20–30 min 22.4 %. **First 20 min: `slot` 77.0 %, confirmed
      98.1 %, `unconf` 0.06 %** (passes). Those spots are gone (the feed is live only).
    - Fix: `pskr.capture` measures the feed's delay (running median of `rx_t − t_tx − 15`) and keeps going to
      last slot + 12 min + that delay (cap 1 h); `session.json` records `pskr_feed_delay_s` and
      `pskr_capture_end_utc`. Tests in `tests/test_pskr.py`.
    - Also fixed: an OpenWebRX handshake refused with 3xx/4xx (`sdr.pajadam.me`: 302) was retried every 2 min
      for the whole run; it's now final. 5xx still retries (`bn-rx`: 502).
    - r05 is kept as recorded (untracked). Its last 10 min lack spots: decide in Phase 5 whether its blocks
      count (they're still cross-confirmed: 92.4 %).
  - **r06, 2026-11-17 17:04–17:34 UTC, North America, 10 m × 3 Kiwis** (Elmira NY, Sutton MA, Duryea PA; `BANDS=20m,17m,15m,10m
    REGION=NA`): only **one band** qualified. 20 m and 17 m had 2 Kiwis each with ≥ 5 decodes; 15 m had 4, but in
    NY, CA, CO and TN, so no three within 1,500 km. North America had 44 fresh Kiwis (Europe 89).
    - Every Kiwi 120/120 slots, no dropped packets; reported rates 11998.88–11999.02 Hz (−81 to −94 ppm).
    - Spots: 171,387; the feed ran 8.8–10.5 min late, and the adaptive tail kept capturing until 17:55:32 UTC.
      `slot` by 5-min block: 73, 69, 63, 71, 67, 69 %. **It's flat, so the tail fix works.**
    - `slot` **69.0 %**, confirmed **88.3 %**, `unconf` **0.24 %** (9 of 3,712).
      - All 9 are visibly random (`O57ZWB BK7NIU R 549 4863`, `CQ KQO/8O3EABT`), 6 of them from KF2DA. So the
        ground truth is sound: no real station is missing from the spots.
      - The rate is high per decode because 10 m here is sparse: 10.7 decodes per slot.
      - Per slot it's 0.025 (runs 2–4: 62 in 4,302 slots, 0.014).
      - **The `unconf` ≤ 0.1 % rule measures density as much as false decodes.** For the ground-truth check, read
        the `unconf` texts instead (Phase 4 needs the user's call: keep the rule, or judge per slot).
    - Confirmers: the scan found 4 live on 10 m, but only `ea8ee` (Canaries) worked: 1,038 decodes.
      - `laradiocb` and `3.websdr.jestok` had no SDR on 10 m when we connected, though their FT8 10 m counter had
        risen during the scan (a background decoder on an SDR we can't attach to?). `openwebrx.py` now logs every
        SDR it tried (`sdrs_tried`) to settle that.
      - `websdr.frogden.org:8443` refused the WebSocket with a 301.
    - So r06 doesn't meet 3d's 2 × 3 or 3e's ≥ 10 confirmers. Next: **r07**, Europe, 80/40/30 m, from 18:01 UTC.
  - **r07, 2026-11-17 18:06–18:36 UTC, Europe, 40 m + 80 m × 3 Kiwis: passes.**
    - Command: `BANDS=80m,40m,30m REGION=EU N_BANDS=2 PER_BAND_RX=4`.
    - 40 m: Kefikon CH, Saalfeld DE, Kamen DE (161 probe decodes per slot). 80 m: HA2NA and HG5ACZ in Hungary,
      Markt Allhau AT (93). 30 m had 1 Kiwi.
    - Slots: 120/120 on four Kiwis, 118 on x26, 104 on hg5acz (timeouts 18:24–18:28, reconnected).
      - No dropped packets.
      - Reported rates 11998.90–11999.01 Hz.
    - 410,654 spots; the feed ran 1.8 min late, against 9–23 min earlier in the day.
    - Acceptance:

      | | Decodes | `slot` | confirmed | `unconf` |
      |---|---|---|---|---|
      | 40 m | 15,090 | 75.9 % | 98.1 % | 0.07 % |
      | 80 m | 11,999 | 63.2 % | 98.3 % | 0.05 % |
      | Whole run | 27,564 | **70.3 %** | **98.2 %** | **0.063 %** (17) |

      The 17 `unconf` decodes are random texts, plus one `71/K1ABC 23` that val.py's `~  K1ABC ` filter misses
      (verify.py drops anything containing `K1ABC` from the pool, so it can't confirm anything).
    - 24 OpenWebRX confirmers streamed (3e); cross-confirmed 91.5 %.

## Phase 4: recording campaign (5–6 runs)

Fill in the date, bands, regions and receivers as each run is recorded. Rotate so the whole set covers 160–10 m,
every continent, and day, dawn/dusk and night. r02's two Kiwi bands count if they pass 2f; the bands r01–r03 lost
(40 m, 80 m, 20 m, 10 m) still need a run of their own.

| # | UTC start | Bands | Regions | Receivers | Slots | Passed? |
|---|---|---|---|---|---|---|
| r02 | 2026-11-15 ~11:52 | 15 m, 17 m (Kiwi only) | EU | 3 + 3 Kiwis | | [ ] (2f) |
| r06 | 2026-11-17 17:04 | 10 m | NA | 3 Kiwis, 1 OpenWebRX | 360 | [x] (`unconf` 0.025/slot, random texts) |
| r07 | 2026-11-17 18:06 | 40 m, 80 m | EU | 3 + 3 Kiwis, 24 OpenWebRX | 702 | [x] |
| r08 | 2026-11-18 00:04 | 20 m, 30 m | NA + relaxed SA (Brazil, 20 m) | 3 + 4 Kiwis + 1 (Brazil), 8 OpenWebRX | 960 | [x] (`slot` 76.0 %, confirmed 96.3 %, `unconf` 0.017/slot) |
| r09 | 2026-11-18 06:03 | 20 m (+ 30 m NZ) | EU + relaxed OC | 3 + 1 Kiwis, 15 OpenWebRX | 477 | [x] (75.5 %, 91.8 %, 5 `unconf`); one EU band only |
| r10 | 2026-11-18 12:04 | 20 m, 17 m | EU + relaxed AS (Thailand, 20 m) | 4 + 4 Kiwis + 1 (Thailand), 13 OpenWebRX | 1,080 | [x] (79.7 %, 98.2 %, 11 `unconf`) |
| r11 | 2026-11-18 19:01 | 160 m, 80 m | EU (AF probed, none passed) | 3 + 4 Kiwis, 11 OpenWebRX | 840 | [x] (75.0 %, 99.0 %, 0.013/slot) |
| r12 | 2026-11-18 19:59 | 30 m (+ 40 m Fuerteventura) | EU + relaxed AF | 3 + 1 Kiwis, 18 OpenWebRX | 475 | [x] (78.5 %, 95.1 %, 0.025/slot) |
| r13 | 2026-11-19 15:32 | 12 m | NA (day); 60 m probed on 24 EU dusk Kiwis, none ≥ 5 decodes | 3 Kiwis, 2 OpenWebRX (France, 0 decodes) | 359 | [x] (`slot` 68.5 %, confirmed 89.4 %, `unconf` 0.019/slot, random) |
| r14 | 2026-11-20 06:20 | 60 m | EU (dawn) | 4 Kiwis (NL, DE, CH, FR), 2 OpenWebRX | 480 | [x] (`slot` 71.3 %, confirmed 98.5 %, `unconf` 0.010/slot, random) |

- 60 m in NA dusk failed three times on 2026-11-19 (`runs/r14-failed{,2,3}`): 22:00 UTC, 3 of 24 probed Kiwis had ≥ 5
  decodes (Florida, New York, Wisconsin; 1,600–2,150 km apart); 22:02, 3 of 31 (North Carolina, New York, Wisconsin;
  NC–WI ~1,600 km); 23:00, 1 of 36. Only ~1 in 10 eligible Kiwis passes on 60 m, and they rarely sit within 1,500 km.

- r08–r12 `unconf` texts read 2026-11-19: all random (`GG6MAU BR0JYK 549 6951`, `CQ T75YUI KD95`), none a real call
  missing from the spots.
- **Africa** (2026-11-18/19): receiverbook and rx-tx.info (`table-sdr-points`, crawled) list only three African
  Kiwi sites: Johannesburg (full 7/7 both times), Gqeberha (6/7, too busy) and Fuerteventura (`ea8bfk`; `il38` is
  the same site, 4 km away). The `JJ00` Kiwis are Russian with `gps=(0,0)`, so country is from the Kiwi's own
  `/status`, not its locator or a proxy's IP. African OpenWebRX instances (Cape Town, Tenerife, Réunion) can
  confirm. r11 failed to place Fuerteventura because each Kiwi was probed on one band (it drew 160 m): since r12,
  `plan` probes each relaxed-region Kiwi on every allowed band that suits its local time, one after another.
- `sets.continent` fixed 2026-11-18: the Levant, Arabia and Cyprus were AF and Algiers/Tunis EU; Africa is now
  bounded by the Maghreb coast and the Suez–Bab-el-Mandeb line (`tests/test_val.py`).
- Tally after r12: r06–r12 4,894 slots (+ r02); every continent; 160, 80, 40, 30, 20, 17, 15, 10 m. Missing 60 m
  and 12 m: r13.
- r13 (2026-11-19): 12 m is busy in NA daytime (15 jt9 decodes/slot), but `slot` is 68.5 %, a little under ~70 %
  (per Kiwi 66.5–69.5 %; the Louisiana Kiwi has 15 % `active`). Counted as passed: confirmed 89.4 %, `unconf`
  random. Tally 5,253 slots; only 60 m is missing (r14).

- [x] **4a.** The total is ≥ 4,000 slots, and every band 160–10 m and every continent appears at least once.
  Done 2026-11-20: r06–r14 5,733 slots (+ r02's 15/17 m), all ten bands 160–10 m, all six continents (AF, SA, OC, AS
  as single relaxed Kiwis), times 00, 06, 12, 15:30 and 17–20 UTC. 60 m needed Europe at dawn: 7 of 48 Kiwis qualified there,
  against 1–3 per try at NA dusk.

## Phase 5: build the sets

- [x] **5a. A set builder** writing `sets/small.txt`, `sets/third.txt` and `sets/full.txt`, with the seed and
  commit at the top, using the selection rules in `CLAUDE.md`.
  - **Built 2026-11-21** (`tools/sets.py`, seed 1909704937) from r02 (15/17 m) and r05–r14. **r05 counts up to
    16:28:15 UTC only** (`--until runs/r05=261117_162815`, its first 20 min; 3d): its spots stop early. New
    `--until` and `blocks_of` tests in `tests/test_val.py`.
  - Sizes: **full 807 blocks** (6,456 scored slots + lead-in), **third 265**, **small 16**. Small covers all 10
    bands, all 6 continents and day/twilight/night; density 5 low, 5 mid, 5 high, 1 nearly empty (the only block
    under 2 decodes/slot in the data: the planner records Kiwis with ≥ 5 probe decodes, so empty blocks are
    rare). 5 of small's 16 blocks are single relaxed-region Kiwis (BR, AF, OC, AS × 2), which have no own
    `xconf`.
  - jt9 on each set (`verify.py --set`, every run):

    | Set | Decodes | `slot` | confirmed | `unconf` |
    |---|---|---|---|---|
    | small | 2,789 | 77.0 % | 96.1 % | 2 |
    | third | 53,322 | 75.4 % | 96.6 % | 43 |
    | full | 161,349 | 75.4 % | 96.8 % | 109 (0.017/slot) |

    Third has about twice the 20 `unconf` that `CLAUDE.md` planned for, so a 2× jump in false decodes shows more
    clearly.
- [x] **5b. Time the small set** with ft8-nn (`bench/run_real.py`), ft8_lib, jt9 and JTDX (defaults) on the M4
  mini (8 workers) and the M1 (6 workers). *Done when* it's ≤ 10 min on both. Check `pmset -g log` for sleep
  first.
  - **M1, 2026-11-28** (8-core Apple M1, AC power, `caffeinate -dims`; not idle: load 1.5–1.8 from other
    sessions). `tools/blocks.py` runs each block as its own job, lead-in first, scored slots only written;
    ft8-nn via `bench/run_real.py` on the blocks laid out as station folders (symlinks), one block per worker.

    | Decoder | Workers | Wall | Per slot per core | Scored decodes | `slot` | confirmed | `unconf` |
    |---|---|---|---|---|---|---|---|
    | jt9 3.0.2 | 6 | 1.93 min | 3.53 s | 2,789 | 77.0 % | 96.1 % | 2 |
    | ft8_lib `9fec6ca` | 6 | 0.02 min | 0.04 s | 1,545 | 75.8 % | 97.1 % | 0 |
    | ft8-nn `models/v4` (`--also-classical`, ft8-nn `9ffe3ce`) | 6 | 4.89 min | 9.5 s | 3,396 | 76.4 % | 94.3 % | 0 |
    | JTDX `2a0e2be` (2.2.x defaults; `tools/jtdx_run.py`, built 2026-11-28) | 6 | 2.25 min | 2.8 s | 2,970 (+ 21 `n/a`) | 76.8 % | 95.6 % | 0 |

    - **9.1 min for all four on the M1: inside 10 min**, with about a minute to spare, on a machine that wasn't
      idle. ft8-nn is 54 % of it. JTDX came in at the 2.2 min its runs 2–4 rate predicted.
    - jt9's block output equals `decodes.txt` line for line in all 16 blocks, so the runner cuts blocks exactly.
    - jt9 costs 3.5 s per slot with 6 in parallel, not the 2.4 s measured one at a time (CLAUDE.md).
    - The slowest jt9 block is the busiest (r08 Brazil 20 m, 149 decodes, 51 s); ft8-nn's busiest block is
      r12 Fuerteventura 40 m (905 decodes incl. lead-in).
  - **Done 2026-11-28** on the M1 alone: the user called 5b done without the M4 run (the M1 is the slower
    machine, and it's inside 10 min).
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

- Answered 2026-11-17: decisions 9–11 (dry runs count, `unconf` per slot, unattended runs with `RELAX_REGION`).
- Storage for `runs/` (3c): the user asked on 2026-11-28 to commit the recordings and push them to Git LFS
  in this repo. Committed: r02, r05–r14 (the set's runs; 7,172 FLAC slots, 1,391 MB, plus 262 `.jsonl.xz`,
  38 MB), each packed copy first unpacked byte for byte to its manifest (7,819 files). Not committed: r01, r03,
  r04, the failed plans, and `runs/*/excluded-ubersdr/` (gitignored).
