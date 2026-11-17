"""Build excluded_sites.json: every receiver site the new validation set must not use.

  python3 tools/excluded_sites.py [--training DIR] [--ft8nn DIR]   # rewrites excluded_sites.json

ft8-nn was trained on the training set's receivers and tuned against validation runs 1-5, so none of those
sites is unseen. Sources, all read at build time (the result is committed, so it survives PLAN.md 6c deleting
runs 1-4):
  - the training set: selection.json (`chosen` and `replaced`) and every recordings/*/meta.json, which also
    catches receivers recorded outside the scripts (K1RA's 160 m Kiwi replaced EI6IZ)
  - this repo's runs 1-4: ./selection.json, run<N>/selection.json and every recordings/*/meta.json
  - ft8-nn collect/runs/*/selection.json (val5 so far exists only there)
Sites are matched by URL and by lat/lon rounded to 0.1 deg (as val.py probe-fresh always did).
"""
import argparse, glob, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "excluded_sites.json")


def first_existing(*paths):
    return next((p for p in paths if p and os.path.exists(p)), None)


def norm_url(u):
    return u.strip().rstrip("/").lower() + "/"


def build(training, ft8nn):
    sites = {}

    def add(rec, source):
        if not rec.get("url") or rec.get("lat") is None:
            return
        u = norm_url(rec["url"])
        e = sites.setdefault(u, dict(url=u, lat=round(float(rec["lat"]), 4), lon=round(float(rec["lon"]), 4),
                                     station=rec.get("station", "")[:80], sources=[]))
        if source not in e["sources"]:
            e["sources"].append(source)

    def add_selection(path, source):
        d = json.load(open(path))
        for c in d.get("chosen", []) + d.get("replaced", []):
            add(c, source)

    def add_metas(pattern, source):
        for m in sorted(glob.glob(pattern)):
            add(json.load(open(m)), source)

    if training:
        add_selection(os.path.join(training, "selection.json"), "training")
        add_metas(os.path.join(training, "recordings", "*", "meta.json"), "training")
    add_selection(os.path.join(ROOT, "selection.json"), "run1")
    add_metas(os.path.join(ROOT, "recordings", "*", "meta.json"), "run1")
    for d in sorted(glob.glob(os.path.join(ROOT, "run[0-9]*"))):
        name = os.path.basename(d)
        if os.path.isdir(d) and os.path.exists(os.path.join(d, "selection.json")):
            add_selection(os.path.join(d, "selection.json"), name)
            add_metas(os.path.join(d, "recordings", "*", "meta.json"), name)
    if ft8nn:
        for sel in sorted(glob.glob(os.path.join(ft8nn, "collect", "runs", "*", "selection.json"))):
            add_selection(sel, "ft8-nn:" + os.path.basename(os.path.dirname(sel)))
    return sorted(sites.values(), key=lambda e: (e["sources"][0], e["url"]))


def load(path=OUT):
    """-> (banned urls, banned 0.1-deg cells, entries)."""
    entries = json.load(open(path))["sites"]
    return ({e["url"] for e in entries}, {(round(e["lat"], 1), round(e["lon"], 1)) for e in entries}, entries)


def is_excluded(url, lat, lon, banned=None):
    urls, cells, _ = banned or load()
    return (url is not None and norm_url(url) in urls) or (round(lat, 1), round(lon, 1)) in cells


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--training", default=first_existing(
        os.environ.get("TRAINING_DIR"), os.path.join(ROOT, "..", "ft8-training-data"),
        os.path.join(ROOT, "..", "ft8-nn", "datasets", "ft8-training-data"),
        os.path.join(ROOT, "..", "ft8-training-data")))
    ap.add_argument("--ft8nn", default=first_existing(os.path.join(ROOT, "..", "ft8-nn"),
                                                      os.path.join(ROOT, "..", "..")))
    a = ap.parse_args()
    if not a.training:
        raise SystemExit("training set not found; pass --training")
    sites = build(a.training, a.ft8nn)
    json.dump(dict(note="Receiver sites excluded from the new validation set (training set + validation runs "
                        "1-5). Match by url or by lat/lon rounded to 0.1 deg. Built by tools/excluded_sites.py.",
                   sites=sites), open(OUT, "w"), indent=1)
    from collections import Counter
    print(f"{len(sites)} sites -> {os.path.relpath(OUT, ROOT)}; by first source: "
          + ", ".join(f"{k}={v}" for k, v in sorted(Counter(e['sources'][0] for e in sites).items())))
