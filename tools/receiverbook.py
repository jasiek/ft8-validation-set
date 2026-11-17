#!/usr/bin/env python3
"""Snapshot of receiverbook.de's receiver list, flattened to one entry per receiver.

    python3 tools/receiverbook.py OUT.json [--types KiwiSDR,OpenWebRX]

https://www.receiverbook.de/map embeds `var receivers = [...]`: a list of sites, each with a `label`,
`location.coordinates = [lon, lat]` and a list of `receivers` (`label`, `version`, `url`, `type`).
Output: a JSON list of {station, lat, lon, label, version, url, type}, the same shape as the 2026-11-04
`receivers.json`. Stdlib only.
"""
import argparse
import json
import sys
import urllib.request

MAP_URL = "https://www.receiverbook.de/map"
UA = {"User-Agent": "ft8-recorder"}
MARKER = "var receivers = "


def fetch_sites(url: str = MAP_URL, timeout: float = 60) -> list:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        html = r.read().decode("utf-8", "replace")
    i = html.find(MARKER)
    if i < 0:
        raise ValueError(f"{MARKER!r} not found in {url}")
    sites, _ = json.JSONDecoder().raw_decode(html, i + len(MARKER))
    return sites


def flatten(sites: list) -> list:
    out = []
    for s in sites:
        lon, lat = (s.get("location") or {}).get("coordinates") or (None, None)
        for rx in s.get("receivers") or []:
            out.append({"station": s.get("label"), "lat": lat, "lon": lon, "label": rx.get("label"),
                        "version": rx.get("version"), "url": rx.get("url"), "type": rx.get("type")})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--types", help="comma-separated receiver types to keep (default: all)")
    a = ap.parse_args(argv)
    sites = fetch_sites()
    rx = flatten(sites)
    if a.types:
        keep = set(a.types.split(","))
        rx = [r for r in rx if r["type"] in keep]
    with open(a.out, "w") as f:
        json.dump(rx, f, ensure_ascii=False, indent=0)
        f.write("\n")
    by_type = {}
    for r in rx:
        by_type[r["type"]] = by_type.get(r["type"], 0) + 1
    print(f"{len(sites)} sites, {len(rx)} receivers: {by_type}", file=sys.stderr)


if __name__ == "__main__":
    main()
