# CLAUDE.md — ft8-validation-set

This repo holds real off-air FT8 recordings from public KiwiSDRs, together with every PSK Reporter FT8 spot
captured on the same bands at the same time. The spots are the ground truth: a decode is real if other
stations heard that transmitter in the same slot. `README.md` describes the data and how to score a decoder;
this file describes how to work in the repo.

**Current work** (branch `new-validation-set-rules`): designing and building a **brand-new validation set**, in
three sizes, with stronger ground truth. **`PLAN.md` is the checklist**: read it first, work through it in
order, tick items off, and write down the numbers you measure, with dates. The design rules the plan follows
are under [Design of the new validation set](#design-of-the-new-validation-set) below.

## Rules that must not be broken

- **The Git LFS objects are the only copy of the audio and spots.** The radio signals were live and the raw
  run folders (`~/tmp/ft8-validation-set/…`) are gone. Never run `git lfs prune`, rewrite history, or
  force-push over the LFS commits.
- **The new set replaces runs 1–4** (decided 2026-11-15). They're deleted **only** at the end (`PLAN.md`
  Phase 6), once the new set is published:
  - Tag the last commit that has them (`v1-runs1-4`) and push the tag.
  - Delete them with a **normal commit**. Never rewrite history or prune LFS.
  - The old data then stays retrievable from the tag, and ft8-nn's submodule pin and its published numbers keep
    working.
  - Until then, runs 1–4 stay as they are.
- **Never edit files listed in a `MANIFEST.sha256`** (`meta.json`, `decodes.txt`, `selection.json`,
  `session.json`, the audio, the spots). The byte-for-byte restore check depends on them. Put new derived data
  in new files.
- **Privacy:**
  - Receiver status pages (`/status`, `/status.json`, `/~~orgstatus`) include admin e-mail addresses
    (OpenWebRX: `receiver.admin`). Keep only the location fields.
  - Don't put the user's name, e-mail or location into requests or data files.
- **Be a good guest on volunteers' receivers:**
  - Leave free channels or clients: Kiwi ≥ 2 free channels; OpenWebRX `max_clients − openwebrx.users` ≥ 3
    before we connect, so ≥ 2 stay free.
  - Respect busy, time-limit and session-limit replies, and back off.
  - Keep the `ft8-recorder` ident and user agent.
  - No parallel probes per receiver; **one** OpenWebRX session per instance, and ≥ 10 s between connects to
    one instance (its bot ban, below).
  - **Never change an OpenWebRX profile** (decided 2026-11-16). Use an instance only if one of its SDRs is
    already on our band. Check the `config` reply right after connecting; attaching with `setsdr` is fine, it
    doesn't retune. If no SDR is on our band, disconnect without starting a decoder.
  - **Keep OpenWebRX sessions to the run** (slots plus about 1 min). While any user is attached, the operator's
    profile schedule is frozen (`owrx/service/schedule.py:295-297`).
- **Work on `new-validation-set-rules`, never on `main`.** Runs 1–4 stay untouched until `PLAN.md` Phase 6.

## Layout

| Run | Folder | Receivers | Window (UTC) | Slots | Spots |
|---|---|---|---|---|---|
| 1 | `.` (`recordings/`, `pskr_spots.jsonl.xz`) | 9 training-set Kiwis, other bands | 2026-11-04 22:17:45–22:47:45 | 1,077 | 920k |
| 2 | `run2/` | 9 fresh sites | 2026-11-04 22:28:30–22:58:30 | 1,077 | 853k |
| 3 | `run3/` | 12 fresh sites (none from run 2) | 2026-11-09 05:32:00–06:02:00 | 1,435 | 556k |
| 4 | `run4/` | 15 fresh sites (none from runs 2–3) | 2026-11-09 15:00:00–15:30:00 | 1,790 | 1,473k |

Every run folder has the same files:

- **`selection.json`**: the chosen receivers and their probe results. These are also the operator credits.
- **`session.json`**: the start and end times, bands and MQTT topics.
- **`pskr_spots.jsonl.xz`**: the spots.
- **`MANIFEST.sha256`**: hashes of the unpacked files.
- **Logs**: `record.log`, plus `decode.log` and `verify_jt9.log` for runs 2–4 (run 1's `verify_jt9.log` sits at
  the repo root). The probe logs sit at the root too: `probe.log`, `runN_probe.log`.
- **`recordings/NN_<band>_<host-slug>/`**, one per receiver, holding:
  - `meta.json`: url, band, dial kHz, station, `lat`/`lon`
  - `decodes.txt`: the jt9 baseline
  - `verified_jt9.tsv`: each decode's tier
  - `slots/YYMMDD_HHMMSS.flac`: one per 15 s slot

`receivers.json` (root) is the receiverbook.de/map snapshot from 2026-11-04 17:27 that runs 2–4 were drawn from.

**The new set** (Phase 4, 2026-11-15 to 11-20; in Git LFS since 2026-11-28) is in `runs/`: r02 (15/17 m Kiwis
only) and r05–r14, 7,172 slots. Each `runs/rNN/` has the files above, plus `receivers.json` (that run's
receiverbook snapshot) and `plan.log`. r05–r14 also have `confirmers/<NN_band_host>/` (OpenWebRX decode
streams: `meta.json`, `owrx_decodes.jsonl.xz`, `owrx_session.jsonl.xz`) and a `kiwi_info.json` per receiver. The runs, with their
results, are listed in `PLAN.md` Phase 4. `sets/{small,third,full}.txt` are the block lists built from them
(`PLAN.md` 5a).

Kept locally, gitignored, never published: `runs/r01`, `r03` (fewer than 3 Kiwis per band), `r04` and the
failed plans `runs/*-failed*/` (no audio), `runs/*/excluded-ubersdr/` and the scheduler logs `runs/*.log`.

Stored vs. derived:

- **In Git LFS** (`.gitattributes`): `*.flac` (slot audio, `flac -8`, lossless) and `*.jsonl.xz` (spots, `xz -9`).
- **Gitignored, rebuilt by unpack**: `*.wav` (slots plus the `*_30min.wav` joins) and `*.jsonl`.
- **Not in the manifests** (they change with every decoder): `decodes_<tag>.txt` and `verified_<tag>.tsv`.

## Environment

- **Python 3.14.2t** (asdf's free-threaded build; decided 2026-11-15/17, `PLAN.md` 1g). `.tool-versions` pins
  it, so `python3` inside this repo is 3.14.2t with the GIL off. Every tool was checked on it on 2026-11-17.
  - All tools are stdlib only; keep it that way.
- **jt9 from WSJT-X 3.0.2 (Improved)** on `PATH`, for `decode` and the probes. On the mini it's at
  `/usr/local/bin/jt9`; on this Mac use `PATH=$HOME/wsjtx-prefix/build:$PATH`. Another jt9 version gives a
  different `decodes.txt`, and **so does another machine**: the M1's build differs from the mini's in 2 of
  run 4's 15 `decodes.txt` (one SNR/frequency, one line order within a slot), whatever the Python version.
- `git-lfs`, `flac`, `xz` (Homebrew).
- Sibling repos:
  - `../ft8-nn` holds the decoders, benches and copies of these tools (`collect/`).
  - `../ft8-training-data` holds the training recordings. Its `selection.json` is needed by `val.py probe*`.
  - In the ft8-nn checkout this repo is the submodule `datasets/ft8-validation-set`.
- Use the session scratchpad for temporary files, never the repo.

## Tools (`tools/`)

| Tool | Does |
|---|---|
| `kiwi.py` | KiwiSDR WebSocket client that writes slot-aligned 15 s WAVs (12 kHz mono int16). Since 2026-11-17 it times slots with the Kiwi's reported `sample_rate` (`PLAN.md` 1e) |
| `pskr.py` | MQTT 3.1.1 subscriber for PSK Reporter (`mqtt.pskreporter.info:1883`, `pskr/filter/v2/<band>/FT8/#`) |
| `val.py` | Runs a recording: `probe`, `probe-fresh`, `probe-owrx` (adds live OpenWebRX `confirmers` to `selection.json`), `record` (Kiwis + confirmers + spots), `decode` (env: `OUTDIR`, `RECEIVERS_JSON`, `N_RX`, `PER_BAND`, `MINUTES`) |
| `verify.py` | Sorts each decode into a tier against the spots (slot > active > repeat > unconf; n/a) |
| `datarepo.py` | `pack` (WAV → FLAC, jsonl → xz) and `unpack` (byte-for-byte, checked against the manifests) |
| `scheduled_run.sh` | One full run started at a set UTC time (made run 4; macOS only, uses BSD `date -j -f`) |
| `openwebrx.py` | `probe` and `scan` (session-free), and `decodes`: an OpenWebRX instance's real-time FT8 decodes, never changing its profile, reconnecting after drops |
| `receiverbook.py` | Snapshot of receiverbook.de, flattened to one entry per receiver (`--types KiwiSDR,OpenWebRX`) |
| `scheduled_run2.sh` | **One run of the new set** at a set UTC time or `now`: `val.py snapshot`, `plan`, `record`, `decode`, `verify.py`, manifest (macOS only) |
| `excluded_sites.py` | Rebuilds `excluded_sites.json`: training set, runs 1–4 and ft8-nn's val5 (decision 7). `val.py` also excludes every `runs/rNN/` |
| `sets.py` | Builds `sets/{small,third,full}.txt` from the new runs (`PLAN.md` 5a, built 2026-11-21; `--until RUN=SLOT` cuts a run short, as r05) |
| `blocks.py` | Decodes a set's blocks with jt9 or ft8_lib (`--set sets/small.txt --decoder jt9 --out ROOT`), each block its own job, lead-in first; writes the scored slots' `decodes_<tag>.txt` and `timing_<tag>_<set>.json` (`PLAN.md` 5b) |

### The ft8-nn copies

`../ft8-nn/collect/` has copies of these tools, plus `manifest.py`. `pskr.py` and `datarepo.py` are identical
apart from their docstrings. **`kiwi.py`, `val.py` and `verify.py` aren't**:

- **ft8-nn `kiwi.py`** takes the USB passband (`lo`, `hi`; default 200–3000 Hz, as every run used). **This
  repo's** times slots with the Kiwi's reported sample rate (2026-11-17); ft8-nn's still counts at 12,000 Hz.

- **ft8-nn `val.py`** writes to `$OUTDIR` (default `.`).
  - It reads the training receivers from `$TRAIN_SELECTION` (default `collect/runs/train/selection.json`).
  - `probe-fresh` excludes the sites in every `collect/runs/*/selection.json`.
- **This repo's `val.py`** reads `../ft8-training-data/selection.json`.
  - `probe-fresh` excludes the sites in every `run<digits>/selection.json` next to it.
  - So archive every run in **both** places, or later runs from the other copy may pick the same receivers again.
- **ft8-nn `verify.py`** changes the default root (`$V`), and doesn't have the 50 km rule (`--near-km`, added
  here 2026-11-17): it scores like `--near-km 0` until `PLAN.md` 6b syncs it.

`ft8-nn/collect/runs/{train,val1..val4}/` hold copies of each run's `selection.json`, `session.json` and
manifest. They match this repo byte for byte (checked 2026-11-14).

The decoder runners live in ft8-nn:

- `bench/run_real.py`: ft8-nn
- `tools/jtdx_run.py`: JTDX, one process per receiver, slots in order
- `tools/ft8lib_run.py`: ft8_lib
- `tools/compare_decoders.py`: compares the decoders' `verified_<tag>.tsv` files

Their timings are in `ft8-nn/docs/decoder-comparison.md`.

## Common tasks

**Restore the data, exactly** (about 5 s per run):

```sh
python3 tools/datarepo.py unpack . --manifest MANIFEST.sha256 --manifest run2/MANIFEST.sha256 \
                                   --manifest run3/MANIFEST.sha256 --manifest run4/MANIFEST.sha256
```

- To get part of the set: `GIT_LFS_SKIP_SMUDGE=1 git clone …`, `git lfs pull --include="run4/**"`, then
  `unpack run4 --manifest run4/MANIFEST.sha256`.
- GitHub's free LFS bandwidth is 10 GiB a month, about 14 full clones.

**Score a decoder:** see `README.md`. Its output goes in `<root>/<station>/decodes_<tag>.txt`, in jt9 or ft8nn
tab format. Then run `python3 tools/verify.py --recordings runN/recordings --spots runN/pskr_spots.jsonl --decodes <root> --tag <tag> --list`.
Runs 1 and 2 were recorded at the same time: add `--xconf-from run2` when scoring run 1 (and `--xconf-from .`
for run 2), so their receivers confirm each other.

**Test the tier logic**: `python3 -m unittest discover tests` (`tests/test_verify.py`, hand-made runs, < 1 s).
Run it after any change to `verify.py`.

**Re-derive the outputs.** Each of these is exact on the machine that made the run (the mini, for runs 1–4);
all were checked against runs 3 and 4 on 2026-11-14. On the M1 (2026-11-17), restore, tiers and manifest match
except those two jt9 files (see Environment).

- **jt9 baseline**: `OUTDIR=runN python3 tools/val.py decode`. This also drops jt9's invented `K1ABC …` decodes.
- **Tiers**: the `verify.py` command above, without `--decodes`, **plus `--near-km 0 --xconf off`**: runs 1–4's
  stored `verified_jt9.tsv` predate the 50 km rule and the `xconf` tier (both 2026-11-17).
- **Manifest**: `python3 ../ft8-nn/collect/manifest.py make runN pskr_spots.jsonl selection.json session.json`,
  **only on a raw run folder** (on an unpacked tree it also hashes the FLACs). Run 1 also lists
  `receivers.json`. On any tree, this gives the same bytes:
  ```sh
  cd runN && { find recordings -type f ! -name 'decodes_*' ! -name 'verified_*' ! -name '.DS_Store' ! -name '*.flac'
               printf '%s\n' pskr_spots.jsonl selection.json session.json; } \
    | LC_ALL=C sort | while read -r f; do shasum -a 256 "$f"; done > MANIFEST.sha256
  ```

**Record a Kiwi run with the current tools** (about 45 min, machine kept awake):

- One shot: `nohup caffeinate -dims tools/scheduled_run.sh runN "YYYY-MM-DD HH:MM:SS" > runN.log 2>&1 &`.
  It runs probe-fresh, record, decode, verify and manifest. The manifest step calls `../ft8-nn/collect/manifest.py`,
  which doesn't exist inside the ft8-nn submodule layout, so use the `shasum` recipe there.
- By hand: `RECEIVERS_JSON=receivers.json OUTDIR=runN N_RX=16 PER_BAND=6 python3 tools/val.py probe-fresh`, then
  `OUTDIR=runN python3 tools/val.py record` and `… decode`, then `verify.py`, then the manifest.

What the steps choose:

- **probe-fresh**:
  - Shuffles the receiver list (unseeded) and keeps one Kiwi per 0.1° site.
  - Drops training-set and earlier-run sites.
  - Requires `/status` to show the Kiwi online, covering 1.8–29 MHz, with ≥ 2 free channels, and no time limit
    shorter than the run plus 10 min.
  - Keeps Kiwis with ≥ 5 jt9 decodes in one probe slot.
- **record**:
  - Starts at the next 15 s boundary.
  - USB 200–3000 Hz, AGC on, no compression.
  - Keeps a slot only if it starts within 0.2 s and is ≥ 90 % complete.
  - Spots are captured until 12 min after the last slot.

**Record a run of the new set** (about an hour, machine kept awake; `PLAN.md` Phases 3–4):

```sh
BANDS=20m,40m REGION=EU N_BANDS=2 PER_BAND_RX=4 nohup caffeinate -dims tools/scheduled_run2.sh r06 "YYYY-MM-DD HH:MM:SS" \
    > runs/r06.log 2>&1 &
```

- `snapshot` saves `receivers.json` (receiverbook, KiwiSDR + OpenWebRX). `plan` takes fresh Kiwi sites
  (`excluded_sites.json` + earlier `runs/rNN/`), one per 0.1° cell, checks `/status` (≥ 2 free channels) and the
  location against the Kiwi's own `grid=`, probes one slot on bands that suit local time (a `RELAX_REGION` Kiwi
  on every such band, one after another), and picks N_BANDS groups of 3–PER_BAND_RX Kiwis 50–1,500 km apart.
  Then it adds every OpenWebRX instance live on those bands as a confirmer (session-free scan).
- `record` opens the confirmers 30 s before the first slot and keeps them 70 s past the last; Kiwis connect
  10 s before it. `verify.py` scores with the new rules (the confirmers are found in `confirmers/`).
- **Manifest of a new run**: as runs 1–4, plus `confirmers/` and `receivers.json`:
  `find recordings confirmers -type f ! -name 'decodes_*' ! -name 'verified_*' ! -name 'markers_*' ! -name '.DS_Store' ! -name '*.flac'`
  plus `pskr_spots.jsonl selection.json session.json receivers.json`, sorted, `shasum -a 256`.

**Publish a run:**

1. `python3 tools/datarepo.py pack runN "$TMPDIR/runN-packed"`. Never pack in place: it crashes with
   `shutil.SameFileError`.
2. `rsync -a --include='*/' --include='*.flac' --include='*.jsonl.xz' --exclude='*' "$TMPDIR/runN-packed/" runN/`.
3. Unpack a copy and check it against the manifest.
4. Update `README.md`.
5. Copy `selection.json`, `session.json`, the manifest and `record.log` to `../ft8-nn/collect/runs/valN/`, and
   update ft8-nn's `docs/data-collection.md`.

**Refresh `receivers.json`:**

- `https://www.receiverbook.de/map` embeds `var receivers = [...]`, a list of sites. Each site has a `label`,
  `location.coordinates = [lon, lat]` and a list of `receivers` (`label`, `version`, `url`, `type`).
- Flatten it to `{station, lat, lon, label, version, url, type}`, one entry per receiver. Parse it with
  `json.JSONDecoder().raw_decode`.
- On 2026-11-15 it had 1,236 sites: 1,256 receivers, 723 of them KiwiSDRs.

**Find a receiver's location:**

- **Kiwi**: `meta.json` `lat`/`lon`, which equal the Kiwi's `/status` `gps=`.
- **Independent checks**:
  - the Kiwi's hand-typed `/status` `grid=`. Ignore the factory default `RF82CI`.
  - a WebSDR's `/~~orgstatus` `Qth:` locator, which can be 10 characters.
  - the operator's PSK Reporter `rl`.
- On 2026-11-15, 596 of 1,256 receiverbook receivers were confirmed within 10 km by one of these.
- A receiver's self-reported coordinates are a **copy** of receiverbook's, so they aren't independent.
- **OpenWebRX**: `/status.json` `receiver.gps` and the `receiver_details` `locator` are the same self-reported
  coordinates (`owrx/details.py`), so they aren't independent either.

## Design of the new validation set

These are the rules `PLAN.md` builds towards. The measured reasons are kept so they can be re-checked, not
dropped. Dates refer to when they were measured.

### What confirms a decode (tiers)

1. **`slot`**: a PSK Reporter reporter **more than 50 km from our receiver** spotted the sender in the same slot
   (±2 s), within ±50 Hz after removing this receiver's frequency offset. The distance comes from the
   reporter's `rl` (its locator's centre). Reporters without a locator count as far. `verify.py` applies it
   by default since 2026-11-17 (`--near-km`, default 50; `0` = any reporter). A decode matched only by near
   reporters drops to `active` (runs 1–4: 64 of them, all to `active`).
2. **`xconf`**: another of our receivers decoded the **same message** in the same slot. `verify.py` scores it by
   default since 2026-11-17 (`--xconf on|off`, `--xconf-from RUN_DIR`; `PLAN.md` 2b). The rule:
   - The other receiver is on the same band and **≥ 50 km away**.
   - Frequencies agree within ±50 Hz, after removing both receivers' offsets; DT is similar (`verify.py`: within
     0.5 s of that receiver pair's median DT difference over a 6-min window).
   - The texts are the same once normalised. If the sender's call is hashed (`<...>`), match on the sender only
     (`verify.py`: a resolved `<CALL>` is `CALL`, and an unresolved `<...>` matches any word in its place).
   - The confirming decode didn't use a-priori information: no jt9 `a1`–`a7`/`?` marker, and none of ft8-nn's
     AP, context or repeat stages.
     **OpenWebRX strips jt9's marker**, so an OpenWebRX decode never confirms a `CQ …` message (see the
     OpenWebRX section for why that is exact).
   - It isn't addressed to `K1ABC`.
   - The decoder at either end can be different.
3. **confirmed** = `slot` or `xconf`. **Spots from SDRs count as confirmations** (decided 2026-11-15), including
   OpenWebRX instances' real-time decodes.
4. **Exclusive decodes need a stronger confirmation** (decided 2026-11-15). We expect ft8-nn to decode far more
   than the other decoders. For a decode that **no other decoder finds on our receiver**, the weak point is our
   receiver's own decoders, so confirm it from **other SDRs** instead: `xconf-strict`.
   - **What it needs**: another SDR decoded the same message in the same slot, with **tight frequency and DT
     tolerances**. The coincidence of time, frequency and full message text is what makes it strong.
     - Set the tolerances from the measured spread of cross-receiver pairs (`PLAN.md` 2b), not by guessing.
     - Remove each receiver's frequency offset first, **and its DT offset**: Kiwi timing is estimated from
       packet arrival.
     - **Kiwi DT drifts within a run**, two ways (`PLAN.md` 1e, 1f, 2b-strict):
       - the Kiwi's audio clock is off: one reported `sample_rate=11998.97` (−86 ppm), and counting samples at
         12,000 Hz moved its DT ~0.2 s in 35 min;
       - the Kiwi drops audio packets, and counting samples never notices: two Kiwis in runs 3–4 moved ~2 s.
       Runs 1–4 have both baked in, so take DT offsets per 6-min window, not one per receiver (`verify.py`
       does). `kiwi.py` now times slots with the reported rate and zero-fills dropped packets from the SND
       sequence number (logged in `kiwi_info.json` `gaps`).
     - **Measured tolerances** (runs 1–4, jt9 pairs; `PLAN.md` 2b-strict): **4 Hz** around the pair's median
       frequency difference and **0.2 s** around its 6-min median DT difference, both the 99th percentile.
       Spot-based frequency offsets are only good to 10–30 Hz.
     - **OpenWebRX streams fit the same tolerances** (r07, 2026-11-17: 58,762 Kiwi–instance matches, `PLAN.md`
       2b): |Δf| p99 2 Hz; 98.1 % within 0.2 s, the misses mostly from one jittery instance.
       In r07 the streams raised jt9's `xconf-strict` share from 81 % (Kiwis alone) to 91 %.
   - **Where the precision comes from**:
     - **OpenWebRX decode streams give `dt` to 0.1 s and an absolute frequency in Hz**, from jt9 on the
       instance. Their DT also carries the server's clock error and DSP latency, so remove a per-instance DT
       offset as for Kiwis. In 1c and 1e every matched pair was within 2 Hz and 0.1 s of our jt9 on a Kiwi,
       after the medians.
     - Otherwise DT precision needs the confirming SDR's **audio**, decoded by us.
   - **Any decoder can confirm**, ft8-nn included: running ft8-nn on the other recorded SDRs is what can confirm
     ft8-nn's weak exclusive decodes. The no-a-priori rule still applies.
   - **Exclude zero-filled gaps.** Two receivers with zero-filled gaps feed a decoder identical input, so a
     deterministic false decode could repeat. Check each decoder on all-zero input. (`verify.py` skips strict
     matches in slots listed in either receiver's `kiwi_info.json` `gaps`.)
   - **`verify.py --others TAG[,TAG]`** implements it (2026-11-17): exclusive = none of those decoders found the
     message on this receiver; tier `xconf-strict` or `unconfirmable`, the normal tier kept in `base_tier`.
     On runs 1–4, jt9 against ft8_lib: 60.2 % of jt9's exclusives in shared slots were `xconf-strict`, and
     none of the 75 exclusive `unconf` ones.
   - **An exclusive decode no SDR confirms is `unconfirmable`**, not proven false. Report it separately, and
     estimate its false-decode rate from the noise-only set (`ft8-nn` `data/bench/noise`) and from the
     `unconf` rate compared with jt9.
5. **`active`**: the sender was spotted on the band within ±10 min, so it's a real station. Count it as real for
   false-decode rates; it just isn't confirmed for this slot.
6. **`unconf`**: about the same as a false decode, for decoders that don't find many exclusive weak signals.
   For ft8-nn, split it into `unconfirmable` exclusives (above) and the rest.

Why (runs 1–4, measured 2026-11-15):

- **PSK Reporter samples transmissions; it doesn't log them all.**
  - Each reporter uploads a given callsign about **once every 20 min**: in run 4 the median gap between
    re-spots was 22 min, none under 2 min, and 85 % of reporter–sender pairs appear once in 42 min.
  - So only 75–77 % of jt9's real decodes are `slot`. **Never require `slot` to keep a decode.**
  - Spots arrive a median of 43–62 s after the transmission ends (99th percentile 5.5–6 min); all arrived
    within 12 min.
- **Weak signals aren't confirmed less often** (≤ −18 dB: 76 % vs 75 % overall).
- **Our own receivers fill the gaps.** Where 2–3 of our receivers shared a band (95,068 decodes):
  - 70 % were also decoded by another of our receivers, and the text matched in 99.5 % of those. The rest were
    senders transmitting two messages in one slot, or hashed calls; no real disagreements.
  - 66 % of PSK Reporter's `active` decodes were cross-confirmed in their own slot.
  - Slot-level confirmation was 76.7 % from PSK Reporter alone and **92.0 % from either**.
- **Random false decodes never repeat on another receiver** (0 of 64 jt9 `unconf` decodes were cross-confirmed).
  Decodes filled in from prior information can repeat: jt9's `K1ABC …` decodes appeared on many receivers.
- **Nearby reporters may be decoding our own audio**: a Kiwi owner's skimmer (K1RA spotted K1RA's Kiwi 2,509
  times in run 1), or an OpenWebRX instance's own uploads. In runs 1–4, 64 of 85,426 `slot` confirmations rested
  only on reporters within 50 km, about as many as all jt9 `unconf` decodes in runs 2–4 (62).
- **Neither source tells you what a decoder missed.** jt9 decoded only 30 % of what reporters within 50 km heard
  (run 4). Measure missed signals against other decoders on the **same audio**.

### Recording rules

- **3–4 receivers per band at the same time**, each ≥ 50 km from the others and ideally within about 1,500 km
  (that limit is a judgement, not a measurement).
  - In runs 3–4, two receivers on a band were cross-confirmed for 15–85 % of decodes; three gave 46–82 %.
  - So two can collapse (run 4's 10 m pair: 15 %); three never dropped below 46 %.
- **About 2 bands × 3–4 receivers per run, over 5–6 runs** at different UTC times (about 00/06/12/18) and days.
  Rotate bands and regions so the whole set covers 160–10 m, every continent, and day, dawn/dusk and night.
  Aim for a full set of 4,000–6,000 slots.
- **Prefer areas with many reporters.**
- **Receivers need a known location**: `lat`/`lon` with ≥ 2 decimals, checked against `grid=`/`rl`. Store
  `grid` and `gps_good` in the new set's `meta.json` (never in the old runs).
- **Audio comes from Kiwis.** OpenWebRX audio is only an option if `PLAN.md` 1d says so (it's ADPCM by
  default, and its frames carry no timestamps). An OpenWebRX instance and a Kiwi within 50 km of each other
  count as one site.
- **Listen with as many SDRs as possible at the same moment**: these are the confirmers for `xconf-strict`.
  - Record audio from the 3–4 receivers per band, and run **all four decoders** on every one of them.
  - During each run, also open the FT8 decode stream of **every suitable OpenWebRX instance** on the run's
    bands that already has an SDR on the band (one session each, the free-client and no-profile-change rules
    above). In Europe that's dozens of confirmers
    for one session each, with no audio. Elsewhere it's a handful (`PLAN.md` 1a).
- **Sites from the training set**: still excluded. **Sites from runs 1–4**: excluded too (decided 2026-11-17),
  since ft8-nn was tuned against them.
- **Spot capture as today**: every band being recorded, until 12 min after the last slot, keeping `t_tx` and
  `rx_t`. `MINUTES` stays 30.
- **Acceptance for each run**, on its own jt9 baseline:
  - jt9 `unconf` about as rare **per receiver-slot** as in runs 2–4 (0.014; 62 in 4,302 slots), and its texts
    visibly random, so no real station is missing from the spots (decided 2026-11-17). As a share of decodes
    it rises on sparse bands by itself (runs 1–4: 0.05–0.08 %; r06's 10 m: 0.24 %, 0.025 per slot).
  - `slot` ≥ ~70 % (runs 1–4: 75–78 %).
  - For a band with 3–4 receivers, confirmed ≥ ~85 %.

### Three sizes, built from blocks

- **The unit is a block: 8 consecutive slots (2 min) from one receiver.**
- **The 2 slots before each block are decoded but not scored.** ft8-nn uses the decodes from 30 s and 60 s
  earlier (`decode_slot(context=…)`). JTDX keeps a memory of earlier messages and a table for resolving hashed
  calls.
- **Run each block as its own short sequence**, lead-in first, for every decoder. With so little lead-in, JTDX
  resolves fewer `<...>` calls (tier `n/a`, not scored). Don't compare `n/a` counts between sets.
- **Each set is a committed list** `sets/<name>.txt`, one block per line (run, receiver folder, first scored
  slot), with the seed at the top. Never draw it again; a changed list gets a new name (`small-v2`).
  Format: `RUN RECEIVER FIRST_SLOT` per line, `#` comments; score it with `verify.py --set sets/<name>.txt`
  (`PLAN.md` 2c).

| Set | Size | Run time for ft8-nn, ft8_lib, jt9 and JTDX (defaults) | What it can tell you |
|---|---|---|---|
| **small** | 16 blocks (128 scored + 32 lead-in) | ~7 min on the M4 mini (8 workers); M1 (6 workers) measured 2026-11-28: **9.1 min** (ft8-nn 4.9, JTDX 2.3, jt9 1.9, ft8_lib < 0.1) | Recall, regressions and ranking. **Not false-decode rates** (jt9 expects about 2 `unconf` decodes, 0–6). |
| **third** | Every 3rd block of every receiver, with a random offset per receiver | ~1/3 of full | 43 jt9 `unconf` decodes (2026-11-21), enough to see a 2× jump in false decodes. |
| **full** | Every block, ≥ 4,000 slots (807 blocks, 6,456 scored slots) | ~3.8 h on the M4 for 5,000 slots | False-decode rates per band and region. |

- **small is chosen greedily**: every band, region and time of day at least once, spread evenly over three
  density levels (< 10, 10–28, > 28 jt9 decodes per slot), plus 1–2 nearly empty blocks. Prefer bands with
  3+ receivers.
- **third and full** are diverse because the recordings are.

Where the sizes come from (full runs of runs 2–4, 4,302 slots, from ft8-nn `docs/decoder-comparison.md`):

| Decoder | Time | Per slot per core |
|---|---|---|
| ft8-nn (`bench/run_real.py`) | 131 min (M4, 8 workers) | ~14.6 s, about 2/3 of the total |
| JTDX defaults | 46.4 min (M4) / 58 min (M1, 6 workers) | ~4.9 s |
| ft8_lib | under 1 min | ~0.03 s |
| jt9 | ~15–20 min (estimate) | 2.4 s, measured on the M1 |

- That's about 195 min for all four, so 10 minutes is about 220 decoded slots.
- Time grows with decodes per slot, so parallelise per block, not per receiver.
- Switching ft8-nn to the C program would change the budget.
- Precision, simulated on runs 2–4 (300 draws of each):
  - **16 blocks**: decodes/slot ±11 %, `slot` rate ±1.5 %, `unconf` 0–6.
  - **36 blocks**: ±2 %, ±0.7 %.
  - **third**: ±0.5 %, ±0.2 %, `unconf` 11–31.
- Every decoder runs on the same blocks, so differences between decoders vary less than these absolute
  numbers; that hasn't been measured yet.
- Use **small** for quick checks and **third** before committing a decoder change. If they disagree, small
  has a blind spot.

### OpenWebRX (real-time confirmers)

Read from the source of **OpenWebRX+** ([luarvique/openwebrx](https://github.com/luarvique/openwebrx) at
`58fc249`, 2026-11-12), which nearly every receiverbook instance runs (`v1.2.1xx`). Upstream
[jketterl/openwebrx](https://github.com/jketterl/openwebrx) (`640c5b0`, 2024-12-11; shows as `v1.2.2`) parses
decodes identically but has no bot ban. Paths below are in OpenWebRX+. **Checked live** against a Kiwi on
2026-11-16 and 2026-11-17 (`PLAN.md` 1c, 1e, 1f): `tools/openwebrx.py` implements it.

**Without a session** (these don't take a client slot, so use them to choose instances)

- `/status.json` (`owrx/controllers/status.py:31-42`): `version`, `max_clients`, `receiver.gps/asl/location`,
  and every SDR's `profiles` (`name`, `center_freq`, `sample_rate`). It also has `receiver.admin`, an e-mail
  address: **drop it.**
- `/metrics.json` (`owrx/metrics.py:42`, `owrx/wsjt.py:315-330`):
  - `openwebrx.users`, the current client count;
  - `wsjt.decodes.<band>.FT8.count`, a counter since restart. It existing proves jt9 is installed; it rising
    means FT8 is being decoded on that band right now;
  - `pskreporter.spots.count`, rising if the instance uploads to PSK Reporter.
- `type=map` WebSocket sessions aren't counted as clients (`owrx/connection.py:593-633`). They stream
  `callsign`, `band`, locator and `lastseen` (server time at parse) for messages with a grid (`owrx/map.py`),
  but no text, frequency or DT. So they're good enough for "the sender was heard", never for `xconf-strict`.

**The decode stream** (a `type=receiver` session)

- WebSocket at `<url>/ws/`. Send `SERVER DE CLIENT client=openwebrx.js type=receiver`; the reply is
  `CLIENT DE SERVER server=openwebrx version=…` (`owrx/connection.py:639-660`). Then
  `{"type":"connectionproperties","params":{"output_rate":12000,"hd_output_rate":48000}}`
  (`htdocs/openwebrx.js:1206-1223`).
- The server sends JSON: `config` (`center_freq`, `samp_rate`, `profile_id`, `sdr_id`, `max_clients`,
  `audio_compression`, …), `receiver_details` (including `session_timeout`, enforced only by the web page's
  refresh), `profiles`, `features`, `modes` (FT8 appears only if jt9 is installed), `clients` (the count).
- To decode FT8: `{"type":"dspcontrol","params":{"mod":"usb","low_cut":…,"high_cut":…,
  "offset_freq":<dial − center_freq>,"secondary_mod":"ft8"}}`, then `{"type":"dspcontrol","action":"start"}`
  (`htdocs/lib/Demodulator.js:332-361`). The dial is `center_freq + offset_freq` (`owrx/dsp.py:269`), so we set
  it exactly.
- Changing band would mean `{"type":"selectprofile","params":{"profile":"<sdr_id>|<profile_id>"}}`
  (`owrx/connection.py:341-346`). That **retunes the SDR for every user on it** and restarts the instance's
  background decoders, so **we never send it** (rules above). `{"type":"setsdr","params":{"sdr":"<id>"}}` only
  attaches to another SDR at its current profile (`owrx/connection.py:421-446`). `setfrequency` needs the
  operator's key.
- Each decode arrives as `{"type":"secondary_demod","value":{…}}` (`owrx/connection.py:526-527`), built in
  `owrx/wsjt.py:392-414`:
  - `msg` = jt9's line `[17:53]`, i.e. **without jt9's a-priori marker** (it sits after column 53; checked on
    all 947 marked jt9 lines in run 4);
  - `freq` = dial + jt9's audio offset: absolute Hz, integer;
  - `dt` with jt9's 0.1 s precision; `db` the SNR;
  - `timestamp` = the slot start (HHMMSS from jt9) **on the date the server parsed it**, in ms
    (`owrx/wsjt.py:338-347`). A slot that ends just before midnight UTC can get the next day's date, so
    take the date from our receive time.
  - plus `mode`, `interval`, and `callsign`/`locator`/`callee` when the message parses.
- **The decoder runs per client.** Our session gets its own chopper (`owrx/dsp.py:699-705`) and runs
  `nice jt9 --ft8 -d 3 <15 s wav>` (`owrx/wsjt.py:114-115`, `owrx/audio/queue.py`) on the operator's CPU, with
  **no MyCall**.
  - Each slot's decodes arrive as **one burst** (≤ 0.3 s), at a delay that depends on the instance: 19–44 s
    after the slot ends in 1c (median 27.5 s), 5–17 s in 1e (median 11.5 s, steady). So keep the session
    open ≥ 60 s past the last slot.
  - After removing the medians, Δf was within 2 Hz and ΔDT within 0.1 s of our jt9 on a Kiwi 112–128 km away
    (1c, 1e).
  - **Wait for the first messages; don't time them.** An instance whose SDR is idle starts it on connect, so
    `modes`/`config` can take seconds. A fixed 4 s wait once refused a working instance as "no FT8".
  - The default SDR is often on another band (1e: 70 cm). `setsdr` to the instance's other SDRs finds the one
    already on ours.
  - Slots are cut on the **server's clock** (`owrx/audio/wav.py:68-90`), so DT includes its clock error and
    its DSP latency.
  - Jobs share one queue (default 2 workers, 10 deep). If it's full, the slot is **dropped**, with only a server
    log line (`owrx/audio/wav.py:119`). A missing slot isn't proof that it was empty. `/metrics.json`
    `decoding.queue.overflow.count` counts these drops; `openwebrx.py` logs it at each session start and end.
    In 1f one slot went missing this way while the instance's latency climbed to 30 s. In r07 it rose on 9 of 24
    instances, none of them the jittery one, so **it isn't a DT-quality flag**.
  - **A rising FT8 counter doesn't promise a session on the band.** In r06–r07, 4 of 31 scanned instances had no
    attachable SDR on the band by the time we connected; `owrx_session.jsonl` logs the SDRs tried
    (`sdrs_tried`).
- **Reconnecting** (1f): a dropped session is reopened 15 s later (doubling to 120 s); FT8 ran again 24 s after
  the drop. A new session has a new decoder, so the slots whose decodes were still due are lost (3 in 1f).
- **Streams contain `K1ABC …` decodes too** (2 in 1f): the `K1ABC` exclusion applies to them.
- **No a-priori marker, and why excluding `CQ …` is exact**: jt9 without a MyCall only has the CQ a-priori
  pass (plus the `K1ABC` artefacts). In runs 2–4, all 1,886 a-priori jt9 decodes (of 86,247) were `CQ …`
  messages (7.9 % of the 23,825 CQs; measured 2026-11-16).
- **Limits** (`owrx/client.py`, `owrx/connection.py:166-184,388-417`, defaults in `owrx/config/defaults.py`):
  - `max_clients` (default 20; the survey saw 3–20) and `max_clients_per_ip`. A full server sends
    `{"type":"backoff","reason":"Too many clients"}` and closes.
  - **Bot ban** (`bot_ban_enabled`, on by default): each connection from our IP within 10 s of another adds
    up to 10 points, and so does each profile change within 10 s of the previous one. At 30 the IP is banned
    for 12 h (`"Client address banned"`).
  - There's no server-side session timeout.
- **Audio** (`0x02` binary frames): `audio_compression` comes from the server (default `adpcm`, lossy) and the
  client can't change it. Frames carry no timestamp.
- **Its own PSK Reporter uploads** (`owrx/reporting/pskreporter.py`): every decode with a callsign **and a
  locator** (`owrx/wsjt.py:300-304`), deduplicated only on `(callsign, timestamp, mode, msg)` and sent in batches
  every 300–330 s. So, unlike WSJT-X, it uploads every slot, but only grid messages. The upload callsign isn't
  exposed anywhere public: match an instance to its uploads by `rl` and by spots.

**Why not UberSDR** (dropped 2026-11-16): its instances decode in batches, not in real time, so their decode
feed couldn't confirm a decode in a given slot. In the first test only 92 of our 447 jt9 decodes matched the
instance's feed. Its PCM recorder (`tools/ubersdr.py`, removed in the commit after `77884a7`) worked, and the
protocol notes are in `CLAUDE.md` at `77884a7`.

## Gotchas

- **`MINUTES` must stay 30.** `datarepo.py unpack` always rebuilds `_30min.wav`.
- **Only run `manifest.py` on a raw run folder.**
- **A mis-tuned Kiwi doesn't spoil a run.** `verify.py` estimates each receiver's frequency offset (median over
  same-slot matches) before the ±50 Hz match. Runs 2–4 have Kiwis 48–319 Hz off.
- **jt9 without a MyCall invents `K1ABC …` decodes** in its a-priori pass. `val.py` drops them;
  `../ft8-training-data` labels still contain 5.
- **Before timing anything on the mini, check `pmset -g log` for sleep.** In "dark wake", heavy CPU triggers a
  thermal-emergency sleep and inflates timings.
- **A shell glob can break `grep --include`.** zsh expands an unquoted `--include=*.py`; quote it.
- **macOS `cat` has no `-A`**; use `cat -v`.
- **Read the encoder, not the comments.** Two UberSDR protocol comments were wrong (byte order, timestamp field);
  the encoder code was right. For OpenWebRX, the parser's column slice is what drops jt9's a-priori markers.
