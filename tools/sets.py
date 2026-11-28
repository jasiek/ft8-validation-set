"""Build the small / third / full block lists of the new validation set (CLAUDE.md "Three sizes, built from blocks").

  python3 tools/sets.py --run runs/r01 --run runs/r02 ... [--until RUN=YYMMDD_HHMMSS] [--seed N] [--out sets]
                        [--suffix -v2]

A block is 8 consecutive slots (2 min) of one receiver, preceded by 2 lead-in slots that are decoded but not
scored; all 10 must be recorded. Blocks are cut from each receiver's first recorded slot + 2, back to back (a
block's lead-in is the previous block's last 2 slots), skipping blocks that would cross a missing slot.
--until cuts a run short: only blocks whose scored slots all start before that slot (for a run whose spots stop
early, e.g. r05; the cut is written into each file's header).

  full   every block
  third  every 3rd block of every receiver, from a random offset per receiver
  small  16 blocks, greedy: every band, region and time of day at least once, spread evenly over the three
         density levels (< 10, 10-28, > 28 jt9 decodes per slot), 1-2 nearly empty blocks (< 2 per slot),
         preferring bands with 3+ receivers

Each file starts with `#` lines (seed, commit, rules) and then one block per line: `<run> <folder> <first scored
slot>`. Never redraw a published list: a changed one gets a new name (--suffix -v2).
"""
import argparse, json, os, random, subprocess, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from verify import parse_decodes, slot_t

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BLOCK, LEAD = 8, 2
SMALL_N = 16


def continent(lat, lon):
    """Coarse continent from coordinates (good enough to spread blocks over regions)."""
    if lat < -10 and 110 <= lon <= 180 or lat < -30 and lon > 100:
        return "OC"
    if lon < -30:
        return "SA" if lat < 12 else "NA"
    # Africa: south of the Mediterranean (the Maghreb coast reaches 37.3 N between Oran and Bizerte; Spain and
    # Gibraltar stay EU), and west of the Red Sea / Suez line, so Sinai, the Levant, Arabia and Cyprus are AS
    maghreb = lat < 35 or (lat < 37.4 and -1.0 <= lon <= 11.5) or (lat < 35.95 and -18 <= lon < -1.0)
    red_sea = 32.5 + (30 - lat) * (43.3 - 32.5) / (30 - 12.6)  # Suez (30 N, 32.5 E) to Bab-el-Mandeb
    if maghreb and -20 <= lon <= 52 and (lat <= 12.5 or lon < red_sea):
        return "AF"
    if lon < 40 and lat >= 35:
        return "EU"
    if lon < 60 and lat >= 45:
        return "EU"
    return "AS" if lat >= -10 else "OC"


def tod(lon, t):
    h = (datetime.fromtimestamp(t, timezone.utc).hour + datetime.fromtimestamp(t, timezone.utc).minute / 60
         + lon / 15) % 24
    return "day" if 8 <= h < 16 else "twilight" if (6 <= h < 8 or 16 <= h < 19) else "night"


def density(per_slot):
    return "empty" if per_slot < 2 else "low" if per_slot < 10 else "mid" if per_slot <= 28 else "high"


def blocks_of(run, folder, until=None):
    d = os.path.join(run, "recordings", folder)
    meta = json.load(open(os.path.join(d, "meta.json")))
    slots = sorted(f[:13] for f in os.listdir(os.path.join(d, "slots")) if f.endswith((".wav", ".flac")))
    ts = sorted({int(slot_t(s)) for s in slots})
    have = set(ts)
    decs = Counter(slot for slot, _, _ in parse_decodes(os.path.join(d, "decodes.txt"))) \
        if os.path.exists(os.path.join(d, "decodes.txt")) else Counter()
    out = []
    if not ts:
        return meta, out
    t = ts[0] + LEAD * 15
    last = ts[-1] if until is None else min(ts[-1], until - 15)
    while t + (BLOCK - 1) * 15 <= last:
        span = [t + 15 * k for k in range(-LEAD, BLOCK)]
        if all(x in have for x in span):
            first = datetime.fromtimestamp(t, timezone.utc).strftime("%y%m%d_%H%M%S")
            n = sum(decs[datetime.fromtimestamp(t + 15 * k, timezone.utc).strftime("%y%m%d_%H%M%S")]
                    for k in range(BLOCK))
            out.append(dict(run=os.path.relpath(os.path.abspath(run), ROOT), folder=folder, first=first, t=t,
                            band=meta["band"], region=continent(meta["lat"], meta["lon"]),
                            tod=tod(meta["lon"], t), per_slot=n / BLOCK, density=density(n / BLOCK)))
            t += BLOCK * 15
        else:
            t += 15
    return meta, out


def pick_small(blocks, rx_per_band, rng, n=SMALL_N):
    """Greedy cover of band, region and time of day, then density levels evenly, 1-2 nearly empty blocks."""
    pool = blocks[:]
    rng.shuffle(pool)
    # bands with 3+ receivers first
    pool.sort(key=lambda b: -min(rx_per_band[(b["run"], b["band"])], 3))
    chosen, used = [], set()
    need = {("band", b["band"]) for b in pool} | {("region", b["region"]) for b in pool} | \
           {("tod", b["tod"]) for b in pool}
    q, r = divmod(n - 2, 3)
    want_density = {"low": q + (r > 0), "mid": q + (r > 1), "high": q, "empty": 2}
    have_density = Counter()

    def gain(b):
        g = len({("band", b["band"]), ("region", b["region"]), ("tod", b["tod"])} & need)
        dens = 1 if have_density[b["density"]] < want_density[b["density"]] else 0
        same_rx = sum(1 for c in chosen if (c["run"], c["folder"]) == (b["run"], b["folder"]))
        return (g, dens, -same_rx)

    while len(chosen) < n and pool:
        cand = [b for b in pool if (b["run"], b["folder"], b["first"]) not in used
                and have_density[b["density"]] < want_density[b["density"]]] or \
               [b for b in pool if (b["run"], b["folder"], b["first"]) not in used]
        if not cand:
            break
        b = max(cand, key=gain)  # max() keeps the first of equals: the shuffled, 3+-receiver-first order
        chosen.append(b)
        used.add((b["run"], b["folder"], b["first"]))
        need -= {("band", b["band"]), ("region", b["region"]), ("tod", b["tod"])}
        have_density[b["density"]] += 1
    return chosen, need


def write(path, header, blocks):
    with open(path, "w") as fh:
        fh.write("".join(f"# {h}\n" for h in header))
        for b in sorted(blocks, key=lambda b: (b["run"], b["folder"], b["first"])):
            fh.write(f"{b['run']} {b['folder']} {b['first']}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True)
    ap.add_argument("--until", action="append", default=[], metavar="RUN=YYMMDD_HHMMSS",
                    help="score only slots of RUN that start before this slot (repeatable)")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--out", default=os.path.join(ROOT, "sets"))
    ap.add_argument("--suffix", default="")
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else random.SystemRandom().randrange(1 << 31)
    rng = random.Random(seed)
    try:
        commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = "?"
    rel = lambda r: os.path.relpath(os.path.abspath(r), ROOT)
    until = {}
    for u in a.until:
        r, _, s = u.partition("=")
        if rel(r) not in map(rel, a.run) or not s:
            raise SystemExit(f"--until {u!r}: expected RUN=YYMMDD_HHMMSS for one of the --run folders")
        until[rel(r)] = int(slot_t(s))
    blocks, per_rx, rx_per_band = [], defaultdict(list), Counter()
    for run in a.run:
        for folder in sorted(os.listdir(os.path.join(run, "recordings"))):
            if not os.path.isdir(os.path.join(run, "recordings", folder, "slots")):
                continue
            meta, bl = blocks_of(run, folder, until.get(rel(run)))
            rx_per_band[(os.path.relpath(os.path.abspath(run), ROOT), meta["band"])] += 1
            blocks += bl
            per_rx[(run, folder)] = bl
    third = []
    for key in sorted(per_rx):
        bl = per_rx[key]
        if bl:
            off = rng.randrange(3)
            third += bl[off::3]
    small, missing = pick_small(blocks, rx_per_band, rng)
    os.makedirs(a.out, exist_ok=True)
    base = [f"seed {seed}", f"commit {commit}", f"runs {' '.join(os.path.relpath(os.path.abspath(r), ROOT) for r in a.run)}",
            f"block = {BLOCK} scored slots after {LEAD} lead-in slots; line = run folder first_scored_slot"] + \
           [f"{r}: only slots before {datetime.fromtimestamp(u, timezone.utc).strftime('%y%m%d_%H%M%S')}"
            for r, u in sorted(until.items())]
    write(os.path.join(a.out, f"full{a.suffix}.txt"), base + [f"full: every block ({len(blocks)})"], blocks)
    write(os.path.join(a.out, f"third{a.suffix}.txt"), base + [f"third: every 3rd block per receiver, random offset ({len(third)})"], third)
    write(os.path.join(a.out, f"small{a.suffix}.txt"),
          base + [f"small: {len(small)} blocks, greedy cover of band/region/time of day, density levels"
                  + (f"; not covered: {sorted(missing)}" if missing else "")], small)
    print(f"seed {seed}: full {len(blocks)} blocks ({len(blocks) * BLOCK} scored slots), third {len(third)}, "
          f"small {len(small)}")
    print("small:", Counter(b["band"] for b in small), Counter(b["region"] for b in small),
          Counter(b["tod"] for b in small), Counter(b["density"] for b in small))
    if missing:
        print("small could not cover:", sorted(missing))


if __name__ == "__main__":
    main()
