"""Decode a set's blocks (sets/<name>.txt) and time it (PLAN.md 5b). Stdlib only.

  python3 tools/blocks.py --set sets/small.txt --decoder jt9 --out ROOT [--workers 6] [--tag jt9]
  python3 tools/blocks.py --set sets/small.txt --decoder ft8lib --exe .../decode_ft8 --out ROOT

Each block is one job: its 2 lead-in slots and 8 scored slots, decoded in order, as its own short sequence
(CLAUDE.md "Three sizes, built from blocks"). Jobs run in parallel, one per worker; per block, not per receiver,
since decode time grows with decodes per slot. Only the scored slots' decodes are written, to
ROOT/<run>/<receiver>/decodes_<tag>.txt in jt9 format, so `verify.py --set ... --decodes ROOT/<run> --tag TAG`
scores them. A lead-in slot of one block can be a scored slot of the previous one (full, third); it's decoded
again as lead-in and never written twice.

ROOT/timing_<tag>_<set>.json: machine, workers, wall time, and per block its decodes and seconds.

Decoders here are the per-slot, stateless ones (jt9 as `val.py decode` runs it, ft8_lib's decode_ft8), so
lead-in only costs time for them. ft8-nn and JTDX carry state between slots: their runners live in ft8-nn.
"""
import argparse, json, os, platform, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify import slot_t

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BLOCK, LEAD = 8, 2
# decode_ft8 prints: "000000 +18.5 +0.96  753 ~  CQ N8UVM EM89"
FT8LIB_LINE = re.compile(r"^\d{6}\s+([+-][\d.]+)\s+([+-][\d.]+)\s+(\d+)\s+~\s+(.*?)\s*$")


def read_set(path):
    """sets/<name>.txt -> [(run, receiver, first scored slot)] in file order."""
    out = []
    for n, line in enumerate(open(path), 1):
        w = line.split("#", 1)[0].split()
        if not w:
            continue
        if len(w) != 3 or not re.match(r"^\d{6}_\d{6}$", w[2]):
            sys.exit(f"{path}:{n}: expected `RUN RECEIVER YYMMDD_HHMMSS`")
        out.append(tuple(w))
    return out


def slot_names(first):
    t0 = slot_t(first)
    return [datetime.fromtimestamp(t0 + 15 * k, timezone.utc).strftime("%y%m%d_%H%M%S")
            for k in range(-LEAD, BLOCK)]


def jt9_slot(wav, _exe):
    from val import jt9_decode  # as `val.py decode`: same flags, K1ABC artefacts dropped
    return jt9_decode(wav)


def ft8lib_slot(wav, exe):
    hhmmss = os.path.basename(wav)[7:13]
    p = subprocess.run([exe, wav], text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    lines = []
    for raw in p.stdout.splitlines():
        m = FT8LIB_LINE.match(raw)
        if m and m.group(4):
            snr, dt, freq, msg = m.groups()
            lines.append(f"{hhmmss} {round(float(snr)):3d} {float(dt):4.1f} {int(freq):4d} ~  {msg}")
    return lines


DECODERS = {"jt9": jt9_slot, "ft8lib": ft8lib_slot}


def run_block(job, decode, exe):
    run, rcv, first = job
    sd = os.path.join(ROOT, run, "recordings", rcv, "slots")
    names = slot_names(first)
    t0 = time.time()
    scored = []
    for k, s in enumerate(names):
        wav = os.path.join(sd, s + ".wav")
        if not os.path.exists(wav):
            sys.exit(f"{run} {rcv} {first}: slot {s} missing (unpack the run first)")
        lines = decode(wav, exe)
        if k >= LEAD:
            scored += [f"{s} {l}" for l in lines]
    return dict(run=run, receiver=rcv, first=first, decodes=len(scored), seconds=round(time.time() - t0, 2)), scored


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--decoder", choices=sorted(DECODERS), required=True)
    ap.add_argument("--exe", default=None, help="decoder binary (ft8lib: decode_ft8)")
    ap.add_argument("--out", required=True, help="ROOT for <run>/<receiver>/decodes_<tag>.txt")
    ap.add_argument("--tag", default=None, help="default: the decoder name")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args()
    tag = a.tag or a.decoder
    if a.decoder == "ft8lib" and not (a.exe and os.access(a.exe, os.X_OK)):
        sys.exit("--decoder ft8lib needs --exe path/to/decode_ft8")
    jobs = read_set(a.set)
    set_name = os.path.splitext(os.path.basename(a.set))[0]
    print(f"{set_name}: {len(jobs)} blocks ({len(jobs) * (BLOCK + LEAD)} slots decoded), {a.decoder}, "
          f"{a.workers} workers", flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        res = list(ex.map(lambda j: run_block(j, DECODERS[a.decoder], a.exe), jobs))
    wall = time.time() - t0
    by_rx = {}
    for info, lines in res:
        by_rx.setdefault((info["run"], info["receiver"]), []).extend(lines)
    for (run, rcv), lines in by_rx.items():
        d = os.path.join(a.out, run, rcv)
        os.makedirs(d, exist_ok=True)
        lines.sort(key=lambda l: l[:13])  # by slot; a stable sort keeps the decoder's order within a slot
        with open(os.path.join(d, f"decodes_{tag}.txt"), "w") as fh:
            fh.write("".join(l + "\n" for l in lines))
    blocks = [info for info, _ in res]
    summary = dict(set=set_name, decoder=a.decoder, tag=tag, exe=a.exe, workers=a.workers,
                   # CPU only: a host name can carry the owner's name
                   machine=f"{subprocess.run(['sysctl', '-n', 'machdep.cpu.brand_string'], capture_output=True, text=True).stdout.strip()}"
                           f" ({os.cpu_count()} cores, {platform.machine()})",
                   started_utc=datetime.fromtimestamp(t0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   wall_s=round(wall, 1), cpu_s=round(sum(b["seconds"] for b in blocks), 1),
                   decodes=sum(b["decodes"] for b in blocks), blocks=blocks)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, f"timing_{tag}_{set_name}.json"), "w") as fh:
        json.dump(summary, fh, indent=1)
    slow = max(blocks, key=lambda b: b["seconds"])
    print(f"wall {wall / 60:.2f} min, block-seconds {summary['cpu_s']:.0f} "
          f"({summary['cpu_s'] / len(jobs) / (BLOCK + LEAD):.2f} s per slot), {summary['decodes']} scored decodes; "
          f"slowest block {slow['seconds']:.0f} s ({slow['run']} {slow['receiver']} {slow['first']}, "
          f"{slow['decodes']} decodes)")


if __name__ == "__main__":
    main()
