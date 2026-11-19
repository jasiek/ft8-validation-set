"""FT8 validation set: KiwiSDR recordings + simultaneous PSK Reporter spots as ground truth.

  python3 tools/val.py probe     -> re-probe known-good Kiwis (from ../ft8-training-data) on bands
                                    suited to their local time; writes selection.json
  RECEIVERS_JSON=rx.json OUTDIR=run2 python3 tools/val.py probe-fresh
                                 -> random receiverbook Kiwis, excluding training sites and earlier runs
                                    (N_RX receivers, default 10; PER_BAND probes per band, default 4)
  RECEIVERS_JSON=rx.json OUTDIR=rNN python3 tools/val.py probe-owrx
                                 -> OpenWebRX instances decoding FT8 live on the selection's bands
                                    (session-free scan); adds them to selection.json as "confirmers"
  python3 tools/val.py record    -> 30 min of slot-aligned WAVs from every selected receiver, plus the
                                    real-time FT8 decodes of every confirmer, while capturing PSK Reporter
                                    MQTT spots for the same bands (+ upload tail)
  python3 tools/val.py decode    -> jt9 baseline decodes.txt + 30-min WAV per receiver

New validation set (runs/rNN/, PLAN.md Phase 3; rules in CLAUDE.md):
  OUTDIR=runs/r05 python3 tools/val.py snapshot  -> receivers.json (receiverbook.de, KiwiSDR + OpenWebRX)
  OUTDIR=runs/r05 BANDS=40m,20m python3 tools/val.py plan
                                 -> N_BANDS (2) bands x PER_BAND_RX (4) Kiwis, each >= 50 km apart and within
                                    1,500 km, fresh sites (excluded_sites.json + earlier runs), location checked
                                    against the Kiwi's grid=; plus every live OpenWebRX instance on those bands
                                    as a confirmer (as probe-owrx)
  OUTDIR=runs/r05 python3 tools/val.py record    -> as above (Kiwis + confirmers + spots)
"""
import concurrent.futures as cf
import glob, json, math, os, random, re, subprocess, sys, tempfile, threading, time, urllib.request, wave
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
import kiwi, openwebrx, pskr

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BASE = os.path.abspath(os.environ.get("OUTDIR", ROOT))  # one folder per recording run
OUT = os.path.join(BASE, "recordings")
RECEIVERS_JSON = os.environ.get("RECEIVERS_JSON")  # flattened receiverbook.de/map list
SOURCE_SEL = os.path.join(ROOT, "..", "ft8-training-data", "selection.json")
MINUTES = int(os.environ.get("MINUTES", 30))
PSKR_TAIL_S = 12 * 60  # reporters batch uploads (up to ~5 min); keep listening after the last slot, plus the
                       # feed's own delay (pskr.capture measures it: 17-23 min on 2026-11-17)
OWRX_LEAD_S = 30  # open confirmer sessions this long before the first slot (connect, attach, start jt9)
OWRX_TAIL_S = 70  # and keep them this long after the last slot (decodes arrive up to ~45 s late; PLAN.md 1c)

BANDS = {"160m": 1840.0, "80m": 3573.0, "60m": 5357.0, "40m": 7074.0, "30m": 10136.0,
         "20m": 14074.0, "17m": 18100.0, "15m": 21074.0, "12m": 24915.0, "10m": 28074.0}

lock = threading.Lock()


def log(*a):
    with lock:
        print(time.strftime("%H:%M:%S"), *a, flush=True)


def local_hour(lon):
    now = datetime.now(timezone.utc)
    return (now.hour + now.minute / 60 + lon / 15) % 24


def candidate_bands(lon, wide=False):
    h = local_hour(lon)
    if 8 <= h < 16:
        return ["20m", "17m", "15m", "10m"] + (["12m"] if wide else [])
    if 6 <= h < 8 or 16 <= h < 19:
        return ["20m", "30m", "40m", "17m"] + (["60m"] if wide else [])
    return ["40m", "80m", "30m", "20m"] + (["160m"] if wide else [])


def jt9_decode(wav_path):
    wav_path = os.path.abspath(wav_path)
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["jt9", "-8", "-d", "3", "-a", d, "-t", d, wav_path],
                           capture_output=True, text=True, cwd=d, timeout=120)
    # jt9 without a MyCall uses placeholder K1ABC; its MyCall-AP pass ("a2") then invents "K1ABC ..." decodes
    return [l.rstrip() for l in r.stdout.splitlines()
            if l.strip() and not l.startswith("<Decode") and "~  K1ABC " not in l]


def probe_rx(rx):
    """Probe candidate bands one after another (one Kiwi channel at a time). Returns [(band, n, sample)]."""
    res = []
    for band in candidate_bands(rx["lon"]):
        d = tempfile.mkdtemp(prefix="probe_")
        try:
            files = kiwi.record_slots(rx["url"], BANDS[band], d, time.time() + 35, max_slots=1,
                                      log=lambda *a: None)
            dec = jt9_decode(os.path.join(d, files[0])) if files else []
        except Exception as e:
            log(f"  {rx['url']} {band}: {e!r}")
            if isinstance(e, kiwi.KiwiError):
                return res  # busy/down: don't keep hammering it
            dec = []
        log(f"  {len(dec):3d} decodes  {band:4s} {rx['url']}  (local {local_hour(rx['lon']):.1f}h)")
        res.append((band, len(dec), dec[:5]))
    return res


def cmd_probe():
    pool = json.load(open(SOURCE_SEL))["chosen"]
    log(f"probing {len(pool)} receivers from {SOURCE_SEL}")
    with cf.ThreadPoolExecutor(len(pool)) as ex:
        results = list(ex.map(probe_rx, pool))
    # greedy: best (rx, band) pairs first, one band per receiver, at most 2 receivers per band
    pairs = sorted(((n, i, band, smp) for i, res in enumerate(results) for band, n, smp in res), reverse=True)
    chosen, used_rx, per_band = [], set(), {}
    for n, i, band, smp in pairs:
        if n < 3 or i in used_rx or per_band.get(band, 0) >= 2:
            continue
        used_rx.add(i)
        per_band[band] = per_band.get(band, 0) + 1
        rx = pool[i]
        chosen.append(dict(url=rx["url"], band=band, freq_khz=BANDS[band], station=rx["station"],
                           lat=rx["lat"], lon=rx["lon"], probe_decodes=n, probe_sample=smp))
    # receivers left over because of the per-band cap: give them their best band anyway
    for n, i, band, smp in pairs:
        if n >= 3 and i not in used_rx:
            used_rx.add(i)
            rx = pool[i]
            chosen.append(dict(url=rx["url"], band=band, freq_khz=BANDS[band], station=rx["station"],
                               lat=rx["lat"], lon=rx["lon"], probe_decodes=n, probe_sample=smp))
    json.dump(dict(probed_utc=datetime.now(timezone.utc).isoformat(), chosen=chosen),
              open(os.path.join(BASE, "selection.json"), "w"), indent=1)
    for c in chosen:
        log(f"chosen {c['band']:4s} {c['probe_decodes']:3d}  {c['url']}  {c['station'][:45]}")


def kiwi_status(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/status", timeout=8) as r:
            txt = r.read().decode("utf-8", "replace")
        return dict(l.split("=", 1) for l in txt.splitlines() if "=" in l)
    except Exception:
        return None


def status_ok(st):
    if not st or st.get("offline") != "no" or st.get("status") != "active":
        return False
    try:
        users, umax = int(st.get("users", 99)), int(st.get("users_max", 0))
        lo, hi = map(int, st.get("bands", "0-0").split("-"))
    except ValueError:
        return False
    return users < umax - 1 and hi >= 29_000_000 and lo <= 1_800_000  # leave a channel for humans


def probe_once(rx, band):
    d = tempfile.mkdtemp(prefix="probe_")
    try:
        info = {}
        files = kiwi.record_slots(rx["url"], BANDS[band], d, time.time() + 35, max_slots=1,
                                  log=lambda *a: None, info=info)
        for key in ("inactivity_timeout_mins", "ip_limit_mins"):
            v = info.get(key, 0) or 0
            if 0 < v < MINUTES + 10:
                return -1, [f"{key}={v}"]
        dec = jt9_decode(os.path.join(d, files[0])) if files else []
        return len(dec), dec[:5]
    except Exception as e:
        return 0, [repr(e)]


EXCLUDED_JSON = os.path.join(ROOT, "excluded_sites.json")


def excluded_sites():
    """URLs and 0.1-deg (lat, lon) cells never to record again: the committed excluded_sites.json (training set,
    runs 1-4 and ft8-nn's val5: decision 7; tools/excluded_sites.py), the training selection if present, and
    every earlier run in this repo (run<N>/ and runs/r<NN>/), except the one being made."""
    used = []
    if os.path.exists(SOURCE_SEL):
        used += json.load(open(SOURCE_SEL))["chosen"]
    for sel in [os.path.join(ROOT, d, "selection.json") for d in sorted(os.listdir(ROOT)) if re.fullmatch(r"run\d+", d)] \
            + sorted(glob.glob(os.path.join(ROOT, "runs", "r[0-9]*", "selection.json"))):
        if os.path.abspath(os.path.dirname(sel)) != BASE and os.path.exists(sel):
            used += json.load(open(sel))["chosen"]
    if os.path.exists(EXCLUDED_JSON):
        used += json.load(open(EXCLUDED_JSON))["sites"]
    elif not os.path.exists(SOURCE_SEL):
        sys.exit(f"neither {EXCLUDED_JSON} nor {SOURCE_SEL} exists: refusing to probe without an exclusion list")
    norm = lambda u: u.strip().rstrip("/").lower() + "/"  # noqa: E731
    return {(round(c["lat"], 1), round(c["lon"], 1)) for c in used} | {norm(c["url"]) for c in used}


def is_banned(banned, url, lat, lon):
    return url.strip().rstrip("/").lower() + "/" in banned or (round(lat, 1), round(lon, 1)) in banned


def cmd_probe_fresh(seed=None):
    """Random KiwiSDRs from receiverbook, excluding every site used in the training set or an earlier run."""
    n_wanted, per_band = int(os.environ.get("N_RX", 10)), int(os.environ.get("PER_BAND", 4))
    rng = random.Random(seed)
    banned = excluded_sites()
    rxs = [r for r in json.load(open(RECEIVERS_JSON)) if r["type"] == "KiwiSDR"
           and not is_banned(banned, r["url"], r["lat"], r["lon"])]
    rng.shuffle(rxs)
    seen, pool = set(), []
    for r in rxs:
        k = (round(r["lat"], 1), round(r["lon"], 1))
        if k not in seen:
            seen.add(k)
            pool.append(r)
    with cf.ThreadPoolExecutor(48) as ex:
        st = list(ex.map(lambda r: kiwi_status(r["url"]), pool))
    pool = [r for r, s_ in zip(pool, st) if status_ok(s_)]
    log(f"{len(pool)} fresh distinct-site kiwis pass status checks")
    jobs, taken = [], set()
    for band in BANDS:
        n = 0
        for r in pool:
            if r["url"] not in taken and band in candidate_bands(r["lon"], wide=True):
                taken.add(r["url"]); jobs.append((r, band)); n += 1
                if n >= per_band:
                    break
    log(f"probing {len(jobs)} (receiver, band) pairs in parallel")
    with cf.ThreadPoolExecutor(len(jobs)) as ex:
        res = list(ex.map(lambda j: probe_once(*j), jobs))
    ranked = sorted(zip(jobs, res), key=lambda x: -x[1][0])
    for (r, band), (n, smp) in ranked:
        log(f"  {n:3d} {band:4s} {r['url']}  ({r['station'][:40]}, local {local_hour(r['lon']):.1f}h)"
            + (f"  {smp[0]}" if n <= 0 and smp else ""))
    chosen, cnt = [], {}
    for cap in (1, 2, 3):  # first one receiver per band, then a second (third) where it pays
        for (r, band), (n, smp) in ranked:
            if len(chosen) < n_wanted and n >= 5 and cnt.get(band, 0) < cap and r["url"] not in {c["url"] for c in chosen}:
                cnt[band] = cnt.get(band, 0) + 1
                chosen.append(dict(url=r["url"], band=band, freq_khz=BANDS[band], station=r["station"],
                                   lat=r["lat"], lon=r["lon"], probe_decodes=n, probe_sample=smp))
    os.makedirs(BASE, exist_ok=True)
    json.dump(dict(probed_utc=datetime.now(timezone.utc).isoformat(), source="receiverbook-fresh",
                   excluded_training_sites=True, excluded_earlier_runs=True, chosen=chosen),
              open(os.path.join(BASE, "selection.json"), "w"), indent=1)
    for c in chosen:
        log(f"chosen {c['band']:4s} {c['probe_decodes']:3d}  {c['url']}  {c['station'][:45]}")


def cmd_probe_owrx(receivers_json=None):
    """Session-free scan for OpenWebRX confirmers on the selection's bands (PLAN.md 3e, decision 6)."""
    path = os.path.join(BASE, "selection.json")
    sel = json.load(open(path))
    bands = sorted({c["band"] for c in sel["chosen"]})
    rx = [r for r in json.load(open(receivers_json or RECEIVERS_JSON)) if r.get("type") == "OpenWebRX" and r.get("url")]
    live = openwebrx.scan([r["url"] for r in rx], bands, log=log)
    by_host = {}
    for c in sorted(live, key=lambda c: -c["ft8_decodes_in_gap"]):
        by_host.setdefault(openwebrx.urlparse(c["url"]).hostname, c)  # one session per instance
    sel["confirmers"] = sorted(by_host.values(), key=lambda c: (c["band"], c["url"]))
    json.dump(sel, open(path, "w"), indent=1)
    for c in sel["confirmers"]:
        log(f"confirmer {c['band']:4s} {c['users']}/{c['max_clients']}  {c['url']}")
    log(f"{len(sel['confirmers'])} confirmers on {bands}")


NEAR_KM, FAR_KM = 50, 1500  # receivers on a band: each >= NEAR_KM from the others, all within FAR_KM


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    return 6371.0 * 2 * math.asin(math.sqrt(math.sin((la2 - la1) / 2) ** 2
                                            + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2))


def cmd_snapshot():
    """OUTDIR/receivers.json: receiverbook.de/map, flattened (KiwiSDR + OpenWebRX entries)."""
    import receiverbook
    os.makedirs(BASE, exist_ok=True)
    sites = receiverbook.fetch_sites()
    flat = [r for r in receiverbook.flatten(sites) if r["type"] in ("KiwiSDR", "OpenWebRX")]
    json.dump(flat, open(os.path.join(BASE, "receivers.json"), "w"), indent=1)
    log(f"receiverbook: {len(sites)} sites; {sum(r['type'] == 'KiwiSDR' for r in flat)} Kiwis, "
        f"{sum(r['type'] == 'OpenWebRX' for r in flat)} OpenWebRX -> {os.path.relpath(BASE, ROOT)}/receivers.json")


def decimals(x):
    s = repr(float(x))
    return len(s.split(".")[1].rstrip("0")) if "." in s else 0


def location_ok(lat, lon, grid):
    """Known location (CLAUDE.md): >= 2 decimals and inside (within 10 km of) the independently typed locator."""
    import verify
    if lat is None or lon is None or min(decimals(lat), decimals(lon)) < 2:
        return False, "fewer than 2 decimals"
    g = (grid or "").strip()
    if not g or g.upper().startswith("RF82CI"):
        return False, "no independent locator"
    c = verify.locator_latlon(g[:6])
    if not c:
        return False, f"bad locator {g!r}"
    # half-diagonal of the square the locator names, plus 10 km
    size = {2: (10, 20), 4: (1, 2), 6: (1 / 24, 2 / 24)}.get(min(len(g), 6) // 2 * 2, (1, 2))
    lim = km(c, (c[0] + size[0] / 2, c[1] + size[1] / 2)) + 10
    d = km(c, (lat, lon))
    return (d <= lim), f"{d:.0f} km from {g} centre (limit {lim:.0f})"


def best_group(cands, n_max=4, n_min=3):
    """Greedy: from each seed, add the best-scoring candidate that keeps every pair >= NEAR_KM and <= FAR_KM.
    cands: [(score, rx)] with rx lat/lon. -> the best-scoring list of rx (n_min..n_max), or []."""
    best, best_score = [], 0
    cands = sorted(cands, key=lambda c: -c[0])
    for s0, seed in cands:
        g, score = [seed], s0
        for s, r in cands:
            if len(g) >= n_max:
                break
            if r["url"] in {x["url"] for x in g}:
                continue
            ds = [km((r["lat"], r["lon"]), (x["lat"], x["lon"])) for x in g]
            if min(ds) >= NEAR_KM and max(ds) <= FAR_KM:
                g.append(r)
                score += s
        if len(g) >= n_min and score > best_score:
            best, best_score = g, score
    return best


def cmd_plan():
    """Choose N_BANDS bands x PER_BAND_RX Kiwis for a run starting now, then the OpenWebRX confirmers.
    Env: OUTDIR (with receivers.json from `snapshot`), BANDS (allowed, comma list; default all), N_BANDS (2),
    PER_BAND_RX (4), KIWI_PROBES (per band, 10), REGION (allowed continents, comma list of NA,SA,EU,AF,AS,OC as
    in sets.continent; default all), RELAX_REGION (continents too sparse for 3-Kiwi groups: one extra group of
    1+ Kiwis there, on top of the N_BANDS groups, confirmed by PSK Reporter and the confirmers only),
    OWRX (0 = no confirmer scan)."""
    from sets import continent
    regions = {x for x in os.environ.get("REGION", "").upper().split(",") if x}
    relax = {x for x in os.environ.get("RELAX_REGION", "").upper().split(",") if x}
    in_region = lambda lat, lon: not regions or continent(lat, lon) in regions | relax  # noqa: E731
    n_bands, per_band_rx = int(os.environ.get("N_BANDS", 2)), int(os.environ.get("PER_BAND_RX", 4))
    kiwi_probes = int(os.environ.get("KIWI_PROBES", 10))
    allowed = [b for b in os.environ.get("BANDS", ",".join(BANDS)).split(",") if b in BANDS]
    banned = excluded_sites()
    rb_path = os.path.join(BASE, "receivers.json")
    rb = json.load(open(rb_path))
    rng = random.Random()
    # --- Kiwis: fresh sites, one per 0.1-deg cell, status OK, location checked against grid=
    kiwis = [r for r in rb if r["type"] == "KiwiSDR" and r.get("url") and r.get("lat") is not None
             and not is_banned(banned, r["url"], r["lat"], r["lon"]) and in_region(r["lat"], r["lon"])]
    rng.shuffle(kiwis)
    seen, pool = set(), []
    for r in kiwis:
        k = (round(r["lat"], 1), round(r["lon"], 1))
        if k not in seen:
            seen.add(k)
            pool.append(r)
    with cf.ThreadPoolExecutor(48) as ex:
        st = list(ex.map(lambda r: kiwi_status(r["url"]), pool))
    kpool = []
    for r, s in zip(pool, st):
        if not status_ok(s):
            continue
        ok, why = location_ok(r["lat"], r["lon"], s.get("grid"))
        if ok:
            kpool.append(dict(r, type="KiwiSDR", grid=s.get("grid"), gps_good=s.get("gps_good"), loc_check=why))
    log(f"{len(kpool)} fresh Kiwis pass status and location checks (of {len(pool)} sites)")
    # --- probes: one slot of jt9 on a band suited to local time, at most kiwi_probes per band. Kiwis in a relaxed
    # region get their own budget (they are few and would rarely be drawn from a mixed pool) and are probed on
    # every allowed band that suits them, one band after another (never two probes on one Kiwi at once)
    jobs, taken = [], set()  # (Kiwi, [bands])
    for band in allowed:
        n = 0
        for r in kpool:
            if (continent(r["lat"], r["lon"]) not in relax and r["url"] not in taken
                    and band in candidate_bands(r["lon"], wide=True)):
                taken.add(r["url"])
                jobs.append((r, [band]))
                n += 1
                if n >= kiwi_probes:
                    break
    rel = [r for r in kpool if continent(r["lat"], r["lon"]) in relax]
    for r in rel[:kiwi_probes]:
        bands = [b for b in allowed if b in candidate_bands(r["lon"], wide=True)]
        if bands:
            jobs.append((r, bands))
    log(f"probing {sum(len(b) for _, b in jobs)} (Kiwi, band) pairs on {len(jobs)} Kiwis"
        + (f" ({len(rel)} in {'/'.join(sorted(relax))}, every suitable band)" if relax else ""))
    with cf.ThreadPoolExecutor(max(len(jobs), 1)) as ex:
        kres = list(ex.map(lambda j: [probe_once(j[0], b) for b in j[1]], jobs))
    per_band = {b: [] for b in allowed}
    for (r, bands), res in zip(jobs, kres):
        for band, (n, smp) in zip(bands, res):
            if relax and continent(r["lat"], r["lon"]) in relax:
                log(f"  {r['station'][:40]} ({continent(r['lat'], r['lon'])}) {band}: {n} decodes")
            if n >= 5:
                per_band[band].append((n, dict(r, band=band, probe_decodes=n, probe_sample=smp)))
    for band, cands in per_band.items():
        if cands:
            log(f"band {band}: {len(cands)} Kiwis with >= 5 decodes/slot: "
                + ", ".join(f"{r['station'][:18]}({r['lat']:.0f},{r['lon']:.0f})"
                            for _, r in sorted(cands, key=lambda c: -c[0])))
    # --- groups, best bands first; each Kiwi on one band only
    chosen, used, groups = [], set(), []
    for band, cands in per_band.items():
        g = best_group(cands, per_band_rx)
        if g:
            groups.append((sum(r["probe_decodes"] for r in g), band, g))
    for score, band, g in sorted(groups, key=lambda x: -x[0]):
        if len({c["band"] for c in chosen}) >= n_bands:
            break
        if any(r["url"] in used for r in g):  # re-choose from the Kiwis no earlier band took
            g = best_group([(s, r) for s, r in per_band[band] if r["url"] not in used], per_band_rx)
            score = sum(r["probe_decodes"] for r in g)
        if len(g) < 3:
            continue
        for r in g:
            used.add(r["url"])
            chosen.append(dict(r, freq_khz=BANDS[band]))
        log(f"band {band}: {len(g)} Kiwis, {score:.0f} probe decodes/slot")
    if relax:  # best group (any size >= 1) of Kiwis in a sparse continent, on any band
        best = None
        for band, cands in per_band.items():
            rc = [(s, r) for s, r in cands if r["url"] not in used and continent(r["lat"], r["lon"]) in relax]
            g = best_group(rc, per_band_rx, n_min=1)
            if g and (best is None or sum(r["probe_decodes"] for r in g) > best[0]):
                best = (sum(r["probe_decodes"] for r in g), band, g)
        if best:
            score, band, g = best
            for r in g:
                used.add(r["url"])
                chosen.append(dict(r, freq_khz=BANDS[band], relaxed_group=True))
            log(f"band {band}: relaxed {'/'.join(sorted(relax))} group of {len(g)}, {score:.0f} probe decodes/slot")
        else:
            log(f"no Kiwi in {'/'.join(sorted(relax))} passed; no relaxed group")
    os.makedirs(BASE, exist_ok=True)
    json.dump(dict(probed_utc=datetime.now(timezone.utc).isoformat(), source="receiverbook-fresh",
                   regions=sorted(regions) or "all", excluded_sites=os.path.relpath(EXCLUDED_JSON, ROOT),
                   bands=sorted({c["band"] for c in chosen}), chosen=chosen),
              open(os.path.join(BASE, "selection.json"), "w"), indent=1)
    for c in chosen:
        log(f"chosen {c['band']:4s} {c['probe_decodes']:5}  {c['url']}  {c['station'][:40]}")
    if chosen and os.environ.get("OWRX", "1") != "0":
        cmd_probe_owrx(rb_path)


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")[:40]


def cmd_record():
    selection = json.load(open(os.path.join(BASE, "selection.json")))
    sel, confirmers = selection["chosen"], selection.get("confirmers", [])
    start = (int(time.time()) // 15 + 1) * 15
    if confirmers and start - time.time() < OWRX_LEAD_S:
        start += 15 * -(-(OWRX_LEAD_S - (start - time.time())) // 15)  # leave the confirmers time to start
    until = start + MINUTES * 60 + 1
    bands = sorted({c["band"] for c in sel})
    topics = [f"pskr/filter/v2/{b}/FT8/#" for b in bands]
    os.makedirs(OUT, exist_ok=True)
    spots = os.path.join(BASE, "pskr_spots.jsonl")
    conf = [c for c in confirmers if c["band"] in bands]
    json.dump(dict(start_utc=start, until_utc=until, pskr_tail_s=PSKR_TAIL_S, bands=bands, topics=topics,
                   **({"owrx_lead_s": OWRX_LEAD_S, "owrx_tail_s": OWRX_TAIL_S,
                       "confirmers": [[c["band"], c["url"]] for c in conf]} if conf else {})),
              open(os.path.join(BASE, "session.json"), "w"), indent=1)
    log(f"recording {len(sel)} receivers from {time.strftime('%H:%M:%S', time.gmtime(start))}Z "
        f"for {MINUTES} min; pskr topics {bands}")
    if conf:
        log(f"{len(conf)} OpenWebRX confirmers")

    pstats = {}
    pthread = threading.Thread(target=pskr.capture, daemon=True,
                               args=(spots, until + PSKR_TAIL_S - time.time(), topics, log),
                               kwargs=dict(last_slot_end=until, tail=PSKR_TAIL_S, stats=pstats))
    pthread.start()

    def run(i, rx):
        rx["dir"] = os.path.join(OUT, f"{i:02d}_{rx['band']}_{slug(rx['url'].split('//')[1])}")
        slots = os.path.join(rx["dir"], "slots")
        os.makedirs(slots, exist_ok=True)
        json.dump(rx, open(os.path.join(rx["dir"], "meta.json"), "w"), indent=1)
        info = {}
        time.sleep(max(0.0, start - 10 - time.time()))  # an earlier connect would record slots before `start`
        attempts = 0
        while time.time() < until and attempts < 5:
            attempts += 1
            try:
                kiwi.record_slots(rx["url"], rx["freq_khz"], slots, until, log=log, info=info)
            except Exception as e:
                log(f"[{rx['url']}] {e!r}; retry in 20s")
                time.sleep(20)
        with open(os.path.join(rx["dir"], "kiwi_info.json"), "w") as f:  # sample_rate etc., after the fact
            json.dump(info, f, indent=1)
        log(f"[{i:02d} {rx['band']}] done: {len(os.listdir(slots))} slots")

    def run_conf(i, c):
        d = os.path.join(BASE, "confirmers", f"{i:02d}_{c['band']}_{slug(c['url'].split('//')[1])}")
        os.makedirs(d, exist_ok=True)
        time.sleep(max(0.0, start - OWRX_LEAD_S - time.time()))
        try:
            openwebrx.decodes(c["url"], c["band"], d, until + OWRX_TAIL_S - time.time(),
                              log=lambda *a: log("[owrx]", *a))
        except openwebrx.Refused as e:
            log(f"[owrx {c['url']}] not used: {e}")
        except Exception as e:
            log(f"[owrx {c['url']}] failed: {e!r}")

    jobs = [lambda i=i, rx=rx: run(i, rx) for i, rx in enumerate(sel)]
    jobs += [lambda i=i, c=c: run_conf(i, c) for i, c in enumerate(conf)]
    with cf.ThreadPoolExecutor(len(jobs)) as ex:
        list(ex.map(lambda f: f(), jobs))
    log(f"audio done; capturing spots for {PSKR_TAIL_S}s after the last slot, plus the feed's delay")
    pthread.join()
    sp = os.path.join(BASE, "session.json")
    ses = json.load(open(sp))
    ses.update(pskr_feed_delay_s=pstats.get("feed_delay_s"), pskr_capture_end_utc=pstats.get("capture_end_utc"))
    json.dump(ses, open(sp, "w"), indent=1)


def cmd_decode():
    dirs = sorted(d for d in os.listdir(OUT) if os.path.isdir(os.path.join(OUT, d)))
    for d in dirs:
        base = os.path.join(OUT, d)
        slots = sorted(f for f in os.listdir(os.path.join(base, "slots")) if f.endswith(".wav"))
        paths = [os.path.join(base, "slots", f) for f in slots]
        with cf.ThreadPoolExecutor(8) as ex:
            decs = list(ex.map(jt9_decode, paths))
        with open(os.path.join(base, "decodes.txt"), "w") as fh:
            for f, dec in zip(slots, decs):
                for l in dec:
                    fh.write(f"{f[:-4]} {l}\n")
        if slots:
            t = lambda f: datetime.strptime(f[:13], "%y%m%d_%H%M%S").replace(tzinfo=timezone.utc).timestamp()
            t0 = t(slots[0])
            nslots = int((t(slots[-1]) - t0) // 15) + 1
            have = {int((t(f) - t0) // 15): p for f, p in zip(slots, paths)}
            silence = b"\0" * (15 * 12000 * 2)
            with wave.open(os.path.join(base, f"{slots[0][:13]}_{d}_{MINUTES}min.wav"), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(12000)
                for k in range(nslots):
                    if k in have:
                        with wave.open(have[k]) as r:
                            w.writeframes(r.readframes(r.getnframes()))
                    else:
                        w.writeframes(silence)
        print(f"{d:45s} slots={len(slots):3d}  decodes={sum(map(len, decs))}")


if __name__ == "__main__":
    {"probe": cmd_probe, "probe-fresh": cmd_probe_fresh, "probe-owrx": cmd_probe_owrx, "record": cmd_record,
     "decode": cmd_decode, "snapshot": cmd_snapshot, "plan": cmd_plan}[sys.argv[1]]()
