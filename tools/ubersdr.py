"""UberSDR recorder: lossless PCM (format=pcm-zstd, protocol version 3) into slot-aligned 15 s WAVs, plus the
instance's own FT8 decodes. Needs Python >= 3.14 for the stdlib zstd module (compression.zstd).

  python3.14 tools/ubersdr.py record URL BAND OUTDIR SECONDS [--directory instances.json]

Writes OUTDIR/slots/YYMMDD_HHMMSS.wav (12 kHz mono int16, same layout as kiwi.py), OUTDIR/meta.json,
OUTDIR/ubersdr_spots.jsonl (the instance's digital spots, every one with our arrival time rx_t) and
OUTDIR/stream_stats.json (packets, RTP gaps, clock checks).

Timing: every packet carries the GPS time (ns) of its first sample, so samples are placed from the stream
itself, not from arrival time. Slot rules as kiwi.py: a slot is written only if it starts within 0.2 s and is
>= 90 % complete; missing samples are zero. Packet format: see CLAUDE.md "UberSDR" (from the server's
pcm_binary.go encoder; its doc comment is wrong about byte order and the timestamp field).
The instance's spots carry `timestamp` = END of the slot (slot start + 15 s).

First test, 2026-11-14 23:44 UTC, K3FEF 40 m, 150 s: 9 slots, 447 jt9 decodes; frequency vs the instance's own
decodes: median 0.0 Hz (max 2 Hz); clock vs server 3-13 ms; packet latency median 45 ms.
"""
import json, os, struct, sys, threading, time, urllib.request, uuid
from compression import zstd
from urllib.parse import urlparse, urlencode

sys.path.insert(0, os.path.dirname(__file__))
import kiwi

RATE, SLOT = 12000, 15
SLOT_N = RATE * SLOT
BANDS = {"160m": 1840.0, "80m": 3573.0, "60m": 5357.0, "40m": 7074.0, "30m": 10136.0,
         "20m": 14074.0, "17m": 18100.0, "15m": 21074.0, "12m": 24915.0, "10m": 28074.0}
UA = {"User-Agent": "ft8-recorder"}
DIRECTORY = "https://instances.ubersdr.org/api/instances?conditions=true"
# directory fields worth keeping; never distance/bearing_degrees (computed from OUR IP address)
KEEP = ("callsign", "name", "location", "latitude", "longitude", "maidenhead", "gps_enabled", "version",
        "max_session_time", "tuning_range")


class WS(kiwi.WS):
    def recv_msg(self):
        """-> (opcode, payload) for one complete text (1) or binary (2) message."""
        payload, first_op = b"", None
        while True:
            b0, b1 = self._read(2)
            fin, op, n = b0 & 0x80, b0 & 0x0F, b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if b1 & 0x80 else None
            data = self._read(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if op == 8:
                raise ConnectionError(f"server closed: {data[2:]!r}")
            if op == 9:
                self.send(data, opcode=10)
                continue
            if op == 10:
                continue
            if op in (1, 2):
                first_op = op
            payload += data
            if fin:
                return first_op, payload


def ws_connect(url, path):
    u = urlparse(url)
    secure = u.scheme == "https"
    return WS(u.hostname, u.port or (443 if secure else 80), path, secure=secure, timeout=15)


def parse_packet(raw):
    """zstd-compressed packet -> (gps_ns, full_header?, rate or None, channels or None, samples_le).

    Per the encoder (pcm_binary.go buildFullHeaderPacket / buildMinimalHeaderPacket), NOT its doc comment:
    every header field is little-endian, and the field documented as "RTP timestamp" is the packet's GPS time
    in ns (the "wall clock ms" field is the same value / 1e6). Samples are radiod's big-endian int16, copied raw.
    """
    p = zstd.decompress(raw)
    magic = struct.unpack_from("<H", p)[0]
    if magic == 0x5043:  # full header, "PC"
        ver = p[2]
        gps_ns = struct.unpack_from("<Q", p, 4)[0]
        rate = struct.unpack_from("<I", p, 20)[0]
        ch = p[24]
        hdr = 29 if ver == 1 else 37
        return gps_ns, True, rate, ch, kiwi.be_to_le(p[hdr:])
    if magic == 0x504D:  # minimal header, "PM"
        gps_ns = struct.unpack_from("<Q", p, 3)[0]
        return gps_ns, False, None, None, kiwi.be_to_le(p[13:])
    raise ValueError(f"unknown packet magic {magic:#06x}")


def record(url, band, outdir, seconds, directory=None):
    url = url.rstrip("/") + "/"
    dial = int(BANDS[band] * 1000)
    inst = next((i for i in directory["instances"] if i["public_url"].rstrip("/") + "/" == url), {}) if directory else {}
    slots_dir = os.path.join(outdir, "slots")
    os.makedirs(slots_dir, exist_ok=True)
    sid = str(uuid.uuid4())
    req = urllib.request.Request(url + "connection", data=json.dumps({"user_session_id": sid}).encode(),
                                 headers={"Content-Type": "application/json", **UA}, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        perm = json.load(r)
    if not perm.get("allowed"):
        sys.exit(f"connection refused: {perm.get('reason')}")
    q = urlencode({"frequency": dial, "mode": "usb", "format": "pcm-zstd", "version": 3, "user_session_id": sid})
    audio = ws_connect(url, f"{urlparse(url).path.rstrip('/')}/ws?{q}")
    audio.send(json.dumps({"type": "tune", "frequency": dial, "mode": "usb", "bandwidthLow": 200, "bandwidthHigh": 3000}))
    spots_ws = ws_connect(url, f"{urlparse(url).path.rstrip('/')}/ws/dxcluster?user_session_id={sid}")
    spots_ws.send(json.dumps({"type": "subscribe_digital_spots"}))
    t_start, until = time.time(), time.time() + seconds
    stop = threading.Event()
    stats = dict(packets=0, full_headers=0, samples=0, gaps=0, gap_ms=0.0, overlaps=0, step_jitter_ms_max=0.0,
                 pongs=[], latency_ms=[], sample_rate=None, channels=None, text_msgs=0, errors=[])

    def spots_loop():
        with open(os.path.join(outdir, "ubersdr_spots.jsonl"), "w") as fh:
            while not stop.is_set():
                try:
                    op, data = spots_ws.recv_msg()
                except Exception as e:
                    if not stop.is_set():
                        stats["errors"].append(f"spots: {e!r}")
                    return
                if op == 1:
                    m = json.loads(data)
                    if m.get("type") == "digital_spot":
                        fh.write(json.dumps(dict(m["data"], rx_t=round(time.time(), 3))) + "\n")

    th = threading.Thread(target=spots_loop, daemon=True)
    th.start()
    buf = {}          # slot index -> bytearray(SLOT_N * 2)
    have = {}         # slot index -> samples present
    first_sample = {} # slot index -> offset (samples) of the earliest sample written
    prev_t = prev_n = None
    started = False
    last_ping = 0
    try:
        while time.time() < until:
            if time.time() - last_ping > 20:
                audio.send(json.dumps({"type": "ping"}))
                last_ping = time.time()
            op, data = audio.recv_msg()
            if op == 1:
                stats["text_msgs"] += 1
                m = json.loads(data)
                if m.get("type") == "pong" and m.get("serverTimeNs"):  # json tag in websocket.go ServerMessage
                    stats["pongs"].append(round(time.time() - m["serverTimeNs"] / 1e9, 4))
                elif m.get("type") == "error":
                    stats["errors"].append(m)
                continue
            gps_ns, full, rate, ch, pcm = parse_packet(data)
            n = len(pcm) // 2
            stats["packets"] += 1
            stats["samples"] += n
            if gps_ns == 0:  # seen once in the first test (2026-11-14): would land in 1970 and fake a huge "gap"
                stats["zero_timestamp_packets"] = stats.get("zero_timestamp_packets", 0) + 1
                continue
            t = gps_ns / 1e9   # GPS time of this packet's first sample
            if full:
                stats["full_headers"] += 1
                if (rate, ch) != (RATE, 1):
                    sys.exit(f"unsupported stream: {rate} Hz, {ch} channels")
                stats["sample_rate"], stats["channels"] = rate, ch
                started = True
            if not started:
                continue  # sample rate unknown until the first full header
            if len(stats["latency_ms"]) < 2000:
                stats["latency_ms"].append(round((time.time() - t) * 1000, 1))
            if prev_t is not None:  # does each packet start where the last one ended?
                d = (t - (prev_t + prev_n / RATE)) * 1000
                stats["step_jitter_ms_max"] = max(stats["step_jitter_ms_max"], round(abs(d), 3))
                if d > 1:
                    stats["gaps"] += 1
                    stats["gap_ms"] += round(d, 1)
                elif d < -1:
                    stats["overlaps"] += 1
            prev_t, prev_n = t, n
            # write samples into slot buffers by absolute position
            pos = 0
            while pos < n:
                ts = t + pos / RATE
                k = int(ts // SLOT)
                off = int(round((ts - k * SLOT) * RATE))
                if off >= SLOT_N:
                    k, off = k + 1, 0
                take = min(n - pos, SLOT_N - off)
                b = buf.setdefault(k, bytearray(SLOT_N * 2))
                b[off * 2:(off + take) * 2] = pcm[pos * 2:(pos + take) * 2]
                have[k] = have.get(k, 0) + take
                first_sample[k] = min(first_sample.get(k, off), off)
                pos += take
    finally:
        stop.set()
        for w in (audio, spots_ws):
            w.close()
    written = []
    for k in sorted(buf):
        if first_sample[k] <= 0.2 * RATE and have[k] >= 0.9 * SLOT_N:
            fn = time.strftime("%y%m%d_%H%M%S", time.gmtime(k * SLOT)) + ".wav"
            kiwi.write_wav(os.path.join(slots_dir, fn), bytes(buf[k]))
            written.append((fn, have[k]))
    meta = dict(url=url, type="UberSDR", band=band, freq_khz=BANDS[band], station=inst.get("location", ""),
                lat=inst.get("latitude"), lon=inst.get("longitude"), grid=inst.get("maidenhead"),
                ubersdr={k: inst[k] for k in KEEP if k in inst}, passband_hz=[200, 3000],
                audio_format="pcm-zstd v3", recorded_utc=[t_start, time.time()])
    json.dump(meta, open(os.path.join(outdir, "meta.json"), "w"), indent=1)
    stats["slots_written"] = [f"{fn} {n / SLOT_N:.1%}" for fn, n in written]
    stats["pong_offset_s"] = dict(n=len(stats["pongs"]), values=stats.pop("pongs"))
    json.dump(stats, open(os.path.join(outdir, "stream_stats.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in stats.items() if k != "slots_written"}, indent=1))
    print(f"wrote {len(written)} slots to {slots_dir}")


if __name__ == "__main__":
    if len(sys.argv) < 6 or sys.argv[1] != "record":
        sys.exit(__doc__)
    dir_json = None
    if "--directory" in sys.argv:
        dir_json = json.load(open(sys.argv[sys.argv.index("--directory") + 1]))
    else:
        with urllib.request.urlopen(urllib.request.Request(DIRECTORY, headers=UA), timeout=30) as r:
            dir_json = json.load(r)
    record(sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5]), dir_json)
