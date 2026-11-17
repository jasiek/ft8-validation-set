#!/usr/bin/env python3
"""OpenWebRX(+) FT8 decode stream: the instance's own real-time jt9 decodes, as a confirmer. Stdlib only.

    python3 tools/openwebrx.py probe   URL BAND                  # session-free: /status.json + /metrics.json
    python3 tools/openwebrx.py scan    RECEIVERS.json BAND[,BAND] # session-free: which instances are live now
    python3 tools/openwebrx.py decodes URL BAND OUTDIR SECONDS   # one receiver session, FT8 decodes only

`decodes` writes OUTDIR/owrx_decodes.jsonl, one decode per line:
    {"rx_t": our arrival time, "slot": "YYMMDD_HHMMSS" (slot start, UTC), "t_slot": epoch s,
     "freq": absolute Hz, "dt": s (0.1), "db": SNR, "msg": text}
and OUTDIR/meta.json (url, band, dial, version, sdr/profile, location; nothing personal) plus
OUTDIR/owrx_session.jsonl (config changes, backoff, errors: everything that isn't a decode).

Protocol and etiquette: CLAUDE.md, "OpenWebRX (real-time confirmers)".
- **Never changes a profile** (PLAN.md decision 6). It attaches to an SDR that is already on the band (trying the
  instance's other SDRs with `setsdr`, which doesn't retune), or disconnects without starting a decoder.
- It refuses if fewer than 3 client slots are free (we take one, >= 2 stay free).
- If someone else moves the SDR off the band mid-session, it stops.
- Network drops: reconnect after 15 s, doubling to 120 s (never < 10 s between connects: the bot ban).
  "Too many clients" or too few free: retry every 120 s. A ban or a missing decoder: stop for good.
  Slots whose decodes hadn't arrived when the connection dropped are lost (a new session has a new decoder).
- The decode's `timestamp` carries the server's parse date, which is wrong for a slot that ends just
  before midnight UTC, so the slot's date is rebuilt from our arrival time.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kiwi import WS  # noqa: E402

UA = {"User-Agent": "ft8-recorder"}
BANDS = {"160m": 1840.0, "80m": 3573.0, "60m": 5357.0, "40m": 7074.0, "30m": 10136.0,
         "20m": 14074.0, "17m": 18100.0, "15m": 21074.0, "12m": 24915.0, "10m": 28074.0}
PASSBAND = (200, 3000)  # Hz above the dial, as for the Kiwis
EDGE = 0.45  # usable fraction of the SDR's half-span (the band edges roll off)
MIN_FREE = 3
RETRY_MIN, RETRY_MAX, RETRY_BUSY = 15, 120, 120  # s; the bot ban counts connects < 10 s apart


class Refused(Exception):
    """The instance can't be used under our rules (no FT8, not on band, ...). Final."""


class Busy(Refused):
    """Full or slow to answer: retry later."""


class Banned(Refused):
    """The instance's bot ban hit our address (12 h). Final, and never retry."""


class OffBand(Refused):
    """Someone else moved the SDR off our band mid-session. Final for this run."""


def http_json(url, timeout=12):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read(2_000_000))


def base_url(url):
    return url if url.endswith("/") else url + "/"


def covers(center, samp_rate, dial_hz):
    if not center or not samp_rate:
        return False
    half = EDGE * samp_rate
    return center - half <= dial_hz + PASSBAND[0] and dial_hz + PASSBAND[1] <= center + half


def probe(url, band):
    """Session-free facts. Keeps only location, version, limits, profiles and counters (drops receiver.admin)."""
    b = base_url(url)
    st = http_json(b + "status.json")
    rcv = st.get("receiver") or {}
    dial = BANDS[band] * 1000
    out = {"url": url, "band": band, "version": st.get("version"), "max_clients": st.get("max_clients"),
           "gps": rcv.get("gps"), "asl": rcv.get("asl"), "location": rcv.get("location"),
           "band_profiles": [p.get("name") for d in st.get("sdrs") or [] for p in d.get("profiles") or []
                             if covers(p.get("center_freq"), p.get("sample_rate"), dial)]}
    try:
        m = http_json(b + "metrics.json")
        out["users"] = (m.get("openwebrx") or {}).get("users")
        out["ft8"] = {k: (v.get("FT8") or {}).get("count")
                      for k, v in ((m.get("wsjt") or {}).get("decodes") or {}).items()
                      if isinstance(v, dict) and "FT8" in v}
        out["pskreporter_spots"] = ((m.get("pskreporter") or {}).get("spots") or {}).get("count")
        # slots the server dropped because its decode queue was full (a counter since restart)
        out["queue_overflow"] = ((((m.get("decoding") or {}).get("queue") or {}).get("overflow")) or {}).get("count")
    except Exception as e:
        out["metrics_error"] = type(e).__name__
    return out


def _ft8_counts(m):
    return {k: (v.get("FT8") or {}).get("count") for k, v in ((m.get("wsjt") or {}).get("decodes") or {}).items()
            if isinstance(v, dict) and "FT8" in v}


def scan(urls, bands, gap=120, workers=32, log=print):
    """Session-free: which instances decode FT8 on `bands` right now. /status.json once and /metrics.json twice,
    `gap` s apart; an FT8 counter that rises is live. One request at a time per host. Returns one entry per
    usable (instance, band): live, a profile covering the band, >= MIN_FREE clients free. Drops receiver.admin."""
    from concurrent.futures import ThreadPoolExecutor
    hosts = {}
    for u in urls:
        hosts.setdefault(urlparse(u).hostname, []).append(u)

    def first(group):
        out = []
        for u in group:
            r = {"url": u}
            try:
                st = http_json(base_url(u) + "status.json")
                rcv = st.get("receiver") or {}
                r.update(version=st.get("version"), max_clients=st.get("max_clients"), gps=rcv.get("gps"),
                         asl=rcv.get("asl"), location=rcv.get("location"),
                         profiles=[(p.get("center_freq"), p.get("sample_rate")) for d in st.get("sdrs") or []
                                   for p in d.get("profiles") or []])
                r["c0"] = _ft8_counts(http_json(base_url(u) + "metrics.json"))
            except Exception as e:
                r["error"] = type(e).__name__
            out.append(r)
        return out

    def second(group):
        for r in group:
            if "c0" in r:
                try:
                    m = http_json(base_url(r["url"]) + "metrics.json")
                    r["c1"], r["users"] = _ft8_counts(m), (m.get("openwebrx") or {}).get("users")
                except Exception as e:
                    r["error"] = type(e).__name__
        return group

    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        groups = list(ex.map(first, hosts.values()))
        time.sleep(max(0.0, t0 + gap - time.time()))
        groups = list(ex.map(second, groups))
    out = []
    for r in (r for g in groups for r in g):
        if "c1" not in r or r.get("users") is None or r.get("max_clients") is None:
            continue
        if r["max_clients"] - r["users"] < MIN_FREE:
            continue
        for band in bands:
            delta = (r["c1"].get(band) or 0) - (r["c0"].get(band) or 0)
            dial = BANDS[band] * 1000
            if delta > 0 and any(covers(cf, sr, dial) for cf, sr in r["profiles"]):
                out.append({"url": r["url"], "band": band, "type": "OpenWebRX", "ft8_decodes_in_gap": delta,
                            "users": r["users"], "max_clients": r["max_clients"], "version": r["version"],
                            "lat_lon": r["gps"], "asl": r["asl"], "location": r["location"]})
    log(f"scan: {len(urls)} instances, {len(out)} live (instance, band) pairs on {bands}")
    return out


def slot_start(ts_ms, rx_t):
    """Slot start (epoch s) from the decode's HHMMSS, on the date that puts it just before our arrival time."""
    tod = datetime.fromtimestamp(ts_ms / 1000, timezone.utc)
    rx = datetime.fromtimestamp(rx_t, timezone.utc)
    t = rx.replace(hour=tod.hour, minute=tod.minute, second=tod.second, microsecond=0)
    if t > rx:  # HHMMSS is later in the day than our arrival: the slot was yesterday (UTC)
        t -= timedelta(days=1)
    return t.timestamp()


class Session:
    def __init__(self, url, timeout=15):
        u = urlparse(url)
        secure = u.scheme == "https"
        self.ws = WS(u.hostname, u.port or (443 if secure else 80), u.path.rstrip("/") + "/ws/",
                     secure=secure, timeout=timeout)
        self.ws.s.settimeout(30)  # no data for 30 s = dead (audio/FFT normally flow continuously)
        self.ws.send("SERVER DE CLIENT client=openwebrx.js type=receiver")
        self.hello = None
        self.config, self.details, self.profiles, self.modes, self.clients = {}, {}, [], [], None

    def recv(self):
        """Next frame. Text JSON -> (type, value, dict); anything else (audio, FFT, hello) -> (None, None, None).
        Returns on every frame so callers can check the clock: audio and FFT frames arrive many times a second.
        The socket keeps one long timeout: kiwi.WS loses frame sync if a timeout hits mid-frame."""
        data = self.ws.recv()
        if data[:1] in (b"\x01", b"\x02", b"\x03", b"\x04", b"\x06"):
            return None, None, None
        try:
            txt = data.decode("utf-8")
        except UnicodeDecodeError:
            return None, None, None
        if txt.startswith("CLIENT DE SERVER"):
            self.hello = txt
            return None, None, None
        try:
            m = json.loads(txt)
        except json.JSONDecodeError:
            return None, None, None
        t, v = m.get("type"), m.get("value")
        if t == "config" and isinstance(v, dict):
            self.config.update(v)
        elif t == "receiver_details":
            self.details = v or {}
        elif t == "profiles":
            self.profiles = v or []
        elif t == "modes":
            self.modes = [x.get("modulation") for x in v or []]
        elif t == "clients":
            self.clients = v
        elif t == "backoff":
            reason = str(m.get("reason"))
            raise (Banned if "banned" in reason.lower() else Busy)(f"backoff: {reason}")
        return t, v, m

    def drain(self, seconds, until=None):
        """Read frames for `seconds`, or until `until()` is true."""
        end = time.time() + seconds
        while time.time() < end and not (until and until()):
            self.recv()

    def send(self, obj):
        self.ws.send(json.dumps(obj))

    def on_band(self, dial):
        return covers(self.config.get("center_freq"), self.config.get("samp_rate"), dial)


def _session(url, band, outdir, end, log, ev, first, on_session=None):
    """One receiver session until `end`. Returns the number of decodes; raises on any failure."""
    dial = int(BANDS[band] * 1000)
    pre = probe(url, band)
    users, mc = pre.get("users"), pre.get("max_clients")
    if users is not None and mc is not None and mc - users < MIN_FREE:
        raise Busy(f"only {mc - users} of {mc} clients free")
    if not pre["band_profiles"]:
        raise Refused(f"no profile covers {band}")

    try:
        s = Session(url)
    except ConnectionError as e:
        m = re.search(r"HTTP/1\.[01] (\d{3})", str(e))
        if m and int(m.group(1)) < 500:  # redirect, auth, not found: it won't change in this run
            raise Refused(f"WebSocket handshake refused: HTTP {m.group(1)}") from e
        raise
    try:
        if on_session:
            on_session(s)
        s.send({"type": "connectionproperties", "params": {"output_rate": 12000, "hd_output_rate": 48000}})
        # an idle SDR starts on connect, so the first messages can take a while
        s.drain(15, until=lambda: s.modes and s.config.get("center_freq") and s.profiles)
        s.drain(1)
        if not s.modes:
            raise Busy("no modes list from the server within 16 s")
        if "ft8" not in s.modes:
            raise Refused("FT8 not available (no jt9 on the server)")
        if s.clients is not None and mc is not None and mc - s.clients < MIN_FREE - 1:
            raise Busy(f"{s.clients} clients incl. us, max {mc}")
        tried = {s.config.get("sdr_id")}
        seen = [[s.config.get(k) for k in ("sdr_id", "center_freq", "samp_rate")]]
        if not s.on_band(dial):
            # attach to the instance's other SDRs at their current profile; never select a profile
            for sid in dict.fromkeys(p["id"].split("|")[0] for p in s.profiles):
                if sid in tried:
                    continue
                tried.add(sid)
                time.sleep(1)
                s.config.pop("center_freq", None)
                s.send({"type": "setsdr", "params": {"sdr": sid}})
                s.drain(10, until=lambda: s.config.get("center_freq"))
                s.drain(1)
                seen.append([sid, s.config.get("center_freq"), s.config.get("samp_rate")])
                if s.on_band(dial):
                    break
        if not s.on_band(dial):
            ev("refused", reason="no SDR on band", center_freq=s.config.get("center_freq"),
               samp_rate=s.config.get("samp_rate"), sdrs_tried=seen)
            raise Refused(f"no SDR currently on {band} (center {s.config.get('center_freq')})")

        cf = s.config["center_freq"]
        if first:
            meta = {"url": url, "type": "OpenWebRX", "band": band, "dial_hz": dial, "version": pre.get("version"),
                    "server_hello": s.hello, "sdr_id": s.config.get("sdr_id"),
                    "profile_id": s.config.get("profile_id"), "center_freq": cf,
                    "samp_rate": s.config.get("samp_rate"), "audio_compression": s.config.get("audio_compression"),
                    "max_clients": mc, "users_before": users, "lat_lon": pre.get("gps"), "asl": pre.get("asl"),
                    "location": pre.get("location"), "locator": s.details.get("locator"),
                    "session_timeout": s.details.get("session_timeout"), "passband_hz": list(PASSBAND),
                    "t_start": time.time(), "t_end_planned": end}
            with open(os.path.join(outdir, "meta.json"), "w") as f:
                json.dump(meta, f, indent=1)
        s.send({"type": "dspcontrol", "params": {"mod": "usb", "low_cut": PASSBAND[0], "high_cut": PASSBAND[1],
                                                  "offset_freq": dial - cf, "secondary_mod": "ft8"}})
        s.send({"type": "dspcontrol", "action": "start"})
        log(f"{url} {band}: on SDR {s.config.get('sdr_id')}/{s.config.get('profile_id')} center {cf}, FT8 started")
        ev("start", users_before=users, queue_overflow=pre.get("queue_overflow"), **{k: s.config.get(k) for k in ("sdr_id", "profile_id", "center_freq",
                                                                          "samp_rate")})

        n = 0
        with open(os.path.join(outdir, "owrx_decodes.jsonl"), "a") as out:
            while time.time() < end:
                t, v, m = s.recv()
                rx_t = time.time()
                if t == "secondary_demod" and isinstance(v, dict) and v.get("mode") == "FT8" and "msg" in v:
                    ts = slot_start(v["timestamp"], rx_t) if v.get("timestamp") else None
                    rec = {"rx_t": round(rx_t, 3),
                           "slot": datetime.fromtimestamp(ts, timezone.utc).strftime("%y%m%d_%H%M%S") if ts else None,
                           "t_slot": ts, "freq": v.get("freq"), "dt": v.get("dt"), "db": v.get("db"), "msg": v["msg"]}
                    out.write(json.dumps(rec) + "\n")
                    out.flush()
                    n += 1
                elif t == "config" and ("center_freq" in v or "samp_rate" in v or "profile_id" in v):
                    ev("config", **{k: v[k] for k in ("center_freq", "samp_rate", "profile_id", "sdr_id") if k in v})
                    if not s.on_band(dial):
                        raise OffBand(f"SDR moved off {band} by someone else")
                elif t in ("sdr_error", "demodulator_error", "log_message"):
                    ev(t, value=v)
        return n
    finally:
        s.ws.close()


def decodes(url, band, outdir, seconds, log=print, on_session=None):
    """Decode stream until `seconds` from now, reconnecting after network errors and busy replies.
    Stops for good on a ban, a missing decoder, or an SDR that isn't (or no longer is) on the band."""
    os.makedirs(outdir, exist_ok=True)
    end = time.time() + seconds
    dpath = os.path.join(outdir, "owrx_decodes.jsonl")
    lines = lambda: sum(1 for _ in open(dpath)) if os.path.exists(dpath) else 0  # noqa: E731
    n0, started, backoff, last_connect = lines(), 0, RETRY_MIN, 0.0
    with open(os.path.join(outdir, "owrx_session.jsonl"), "a") as evlog:
        def ev(kind, **kw):
            nonlocal started
            started += kind == "start"
            evlog.write(json.dumps({"t": round(time.time(), 3), "event": kind, **kw}) + "\n")
            evlog.flush()

        while time.time() < end:
            time.sleep(max(0.0, last_connect + RETRY_MIN - time.time()))  # bot ban: >= 10 s between connects
            last_connect = t0 = time.time()
            try:
                _session(url, band, outdir, end, log, ev, started == 0, on_session)
                break
            except Banned as e:
                ev("banned", reason=str(e))
                raise
            except OffBand as e:
                ev("stop", reason=str(e))
                log(f"{url}: {e}; stopping")
                break
            except Busy as e:
                ev("busy", reason=str(e), retry_in=RETRY_BUSY)
                log(f"{url}: {e}; retrying in {RETRY_BUSY} s")
                wait = RETRY_BUSY
            except Refused as e:
                if started == 0:
                    raise
                ev("stop", reason=str(e))
                log(f"{url}: {e}; stopping")
                break
            except urllib.error.HTTPError as e:
                if e.code < 500:  # status/metrics page refused: final, as a refused handshake
                    if started == 0:
                        raise Refused(f"HTTP {e.code} from the status pages") from e
                    ev("stop", reason=f"HTTP {e.code}")
                    log(f"{url}: HTTP {e.code}; stopping")
                    break
                if time.time() - t0 > 60:
                    backoff = RETRY_MIN
                ev("disconnect", error=repr(e)[:200], retry_in=backoff)
                log(f"{url}: {e!r}; reconnecting in {backoff} s")
                wait, backoff = backoff, min(backoff * 2, RETRY_MAX)
            except (OSError, ConnectionError, ValueError) as e:  # socket.timeout and ssl errors are OSErrors
                if time.time() - t0 > 60:
                    backoff = RETRY_MIN  # the session was up for a while: start the backoff again
                ev("disconnect", error=repr(e)[:200], retry_in=backoff)
                log(f"{url}: {e!r}; reconnecting in {backoff} s")
                wait, backoff = backoff, min(backoff * 2, RETRY_MAX)
            time.sleep(max(0.0, min(wait, end - time.time())))
        total = lines() - n0
        try:
            qo = probe(url, band).get("queue_overflow")  # session-free; compare with the "start" events
        except Exception:
            qo = None
        ev("end", sessions=started, decodes=total, queue_overflow=qo)
    log(f"{url} {band}: {total} decodes, {started} session(s)")
    return total


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if len(a) >= 3 and a[0] == "probe":
        print(json.dumps(probe(a[1], a[2]), indent=1))
    elif len(a) >= 3 and a[0] == "scan":
        urls = [r["url"] for r in json.load(open(a[1])) if r.get("type") == "OpenWebRX" and r.get("url")]
        print(json.dumps(scan(urls, a[2].split(",")), indent=1))
    elif len(a) >= 5 and a[0] == "decodes":
        try:
            decodes(a[1], a[2], a[3], float(a[4]))
        except Refused as e:
            print(f"refused: {e}", file=sys.stderr)
            sys.exit(2)
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
