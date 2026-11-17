"""Unit tests for tools/verify.py's tier logic on small hand-made runs (PLAN.md 2d). Stdlib only.

    python3 -m unittest discover tests
"""
import contextlib
import io
import json
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import verify as V  # noqa: E402

BAND, DIAL_KHZ = "20m", 14074.0
DIAL = DIAL_KHZ * 1000
S0 = "261117_120000"  # a slot; others are S0 + 15 s * k
KM_PER_DEG_LAT = V.km((0.0, 0.0), (1.0, 0.0))
LOC = "JO62QM"  # reporter locator; its centre is LOC_C
LOC_C = V.locator_latlon(LOC)


def slot(k):
    t = V.slot_t(S0) + 15 * k
    return V.datetime.fromtimestamp(t, V.timezone.utc).strftime("%y%m%d_%H%M%S")


def north(p, km):
    """A point `km` due north of p."""
    return (p[0] + km / KM_PER_DEG_LAT, p[1])


def jt9(sl, f0, text, dt=0.2, snr=-10, mark=""):
    return f"{sl} {sl[7:]} {snr:3d} {dt:4.1f} {int(f0):4d} ~  {text}" + (f"     {mark}" if mark else "")


def spot(call, sl, f0, rl=LOC, rc="R1"):
    t = int(V.slot_t(sl))
    return {"sc": call, "b": BAND, "f": int(DIAL + f0), "t": t, "t_tx": t, "rc": rc, "rl": rl, "md": "FT8"}


class Run:
    """A run folder: recordings/<rx>/{meta.json, decodes.txt, ...}, confirmers/<name>/..., pskr_spots.jsonl."""

    def __init__(self, root, name="run"):
        self.dir = os.path.join(root, name)
        os.makedirs(os.path.join(self.dir, "recordings"))
        self.spots = []

    def rx(self, name, pos, lines=(), **files):
        d = os.path.join(self.dir, "recordings", name)
        os.makedirs(d)
        write(os.path.join(d, "meta.json"), json.dumps({"band": BAND, "freq_khz": DIAL_KHZ, "lat": pos[0], "lon": pos[1]}))
        write(os.path.join(d, "decodes.txt"), "".join(l + "\n" for l in lines))
        for fn, content in files.items():
            write(os.path.join(d, fn.replace("__", ".")), content if isinstance(content, str) else json.dumps(content))
        return d

    def owrx(self, name, pos, recs):
        d = os.path.join(self.dir, "confirmers", name)
        os.makedirs(d)
        write(os.path.join(d, "meta.json"), json.dumps({"band": BAND, "dial_hz": int(DIAL),
                                                         "lat_lon": {"lat": pos[0], "lon": pos[1]}}))
        with open(os.path.join(d, "owrx_decodes.jsonl"), "w") as f:
            for sl, f0, text, dt in recs:
                f.write(json.dumps({"slot": sl, "freq": int(DIAL + f0), "dt": dt, "db": -10, "msg": text}) + "\n")

    def score(self, *args, tag="jt9"):
        with open(os.path.join(self.dir, "pskr_spots.jsonl"), "w") as f:
            for s in self.spots:
                f.write(json.dumps(s) + "\n")
        argv = ["verify.py", "--recordings", os.path.join(self.dir, "recordings"),
                "--spots", os.path.join(self.dir, "pskr_spots.jsonl")] + list(args)
        out, old = io.StringIO(), sys.argv
        try:
            sys.argv = argv
            with contextlib.redirect_stdout(out):
                V.main()
        finally:
            sys.argv = old
        self.log = out.getvalue()
        res = {}
        rec = os.path.join(self.dir, "recordings")
        set_name = None
        if "--set" in args:
            set_name = os.path.splitext(os.path.basename(args[list(args).index("--set") + 1]))[0]
        for st in sorted(os.listdir(rec)):
            fn = f"verified_{tag}_{set_name}.tsv" if set_name else f"verified_{tag}.tsv"
            p = os.path.join(rec, st, fn)
            if os.path.exists(p):
                rows = read(p).splitlines()
                hdr = rows[0].split("\t")
                res[st] = [dict(zip(hdr, r.split("\t"))) for r in rows[1:]]
        return res


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def read(path):
    with open(path) as f:
        return f.read()


def tiers(rows):
    return {(r["slot"], r["text"]): r["tier"] for r in rows}


class Helpers(unittest.TestCase):
    def test_locator_centres(self):
        lat, lon = V.locator_latlon("JO62QM")
        self.assertAlmostEqual(lat, 52.5208333, places=5)
        self.assertAlmostEqual(lon, 13.375, places=5)
        lat, lon = V.locator_latlon("FN42do31")  # 8 characters: digits split by 10
        self.assertAlmostEqual(lat, 42.5895833, places=5)
        self.assertAlmostEqual(lon, -71.7208333, places=5)
        self.assertEqual(V.locator_latlon("JO62"), (52.5, 13.0))
        for bad in ("", "J", "JO6", "ZZ00", "JO62QZ", "FN42d"):
            self.assertIsNone(V.locator_latlon(bad), bad)

    def test_km(self):
        self.assertAlmostEqual(V.km((0, 0), (0, 1)), 2 * math.pi * 6371 / 360, places=6)
        self.assertEqual(V.km((10, 20), (10, 20)), 0)

    def test_sender(self):
        self.assertEqual(V.sender("CQ W1ABC FN42"), "W1ABC")
        self.assertEqual(V.sender("CQ DX W1ABC FN42"), "W1ABC")
        self.assertEqual(V.sender("K2XYZ W1ABC/P -05"), "W1ABC")
        self.assertIsNone(V.sender("K2XYZ <...> RR73"))
        self.assertIsNone(V.sender("CQ <...>"))

    def test_a_priori_markers_are_stripped_and_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "decodes.txt")
            write(p, "\n".join([jt9(S0, 1000, "CQ W1ABC FN42", mark="a1"),
                                          jt9(S0, 1100, "CQ K2XYZ FN31", mark="? a1"),
                                          jt9(S0, 1200, "CQ N3QQ FM19", mark="?"),
                                          jt9(S0, 1300, "K2XYZ W1ABC -05")]) + "\n")
            got = [(t, ap) for _, _, _, t, ap in V.parse_full(p)]
        self.assertEqual(got, [("CQ W1ABC FN42", True), ("CQ K2XYZ FN31", True), ("CQ N3QQ FM19", True),
                               ("K2XYZ W1ABC -05", False)])

    def test_ft8nn_methods_and_jtdx_markers(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "decodes_nn.txt")
            rows = [("bp0", False), ("osd0", False), ("osd_bp0", False), ("bp_er1", False), ("osd_cc2", False),
                    ("osd_bp_cc0", False), ("bp_ap0", True), ("osd_ap01", True), ("bp_cx0", True), ("osd_cx1", True),
                    ("rp0", True), ("rp", True)]
            write(p, "".join(f"{S0}\t{1000 + k}.0\t0.2\t{m}\tK{k}AA W1ABC -05\t00\t-10\n" for k, (m, _) in enumerate(rows)))
            self.assertEqual([ap for *_, ap in V.parse_full(p)], [ap for _, ap in rows])
            q = os.path.join(d, "decodes_jtdx.txt")
            write(q, "".join(jt9(S0, 1000 + k, f"K{k}AA W1ABC -05") + "\n" for k in range(4)))
            write(os.path.join(d, "markers_jtdx.tsv"),
                  "".join(f"{S0}\t{1000 + k}\t{mk}\tK{k}AA W1ABC -05\n" for k, mk in enumerate("-*^.")))
            self.assertEqual([ap for *_, ap in V.parse_full(q)], [False, True, True, False])

    def test_same_message(self):
        m = V.match_text
        self.assertTrue(V.same_message(m("<K2XYZ> W1ABC -10"), m("K2XYZ W1ABC -10")))  # resolved hash
        self.assertTrue(V.same_message(m("<...> W1ABC -10"), m("K2XYZ W1ABC -10")))    # unresolved hash
        self.assertTrue(V.same_message(m("K2XYZ  W1ABC   -10"), m("K2XYZ W1ABC -10")))  # spacing
        self.assertFalse(V.same_message(m("<...> W1ABC -10"), m("K2XYZ W1ABC -11")))
        self.assertFalse(V.same_message(m("CQ W1ABC FN42"), m("K2XYZ W1ABC -05")))     # same sender only
        self.assertFalse(V.same_message(m("K2XYZ W1ABC"), m("K2XYZ W1ABC RR73")))


class SlotTier(unittest.TestCase):
    def test_50_km_boundary(self):
        """A reporter's locator centre 49.9 km away doesn't confirm `slot`; 50.1 km away does."""
        for dist, want in ((49.9, "active"), (50.1, "slot")):
            with tempfile.TemporaryDirectory() as d:
                r = Run(d)
                rx = north(LOC_C, dist)
                r.rx("A", rx, [jt9(S0, 1000, "K2XYZ W1ABC -05")])
                r.spots.append(spot("W1ABC", S0, 1000))
                got = r.score("--xconf", "off")["A"][0]["tier"]
                self.assertEqual(got, want, f"{dist} km")
                if want == "active":
                    self.assertIn("within 50 km (not counted as `slot`): 1", r.log)

    def test_no_locator_counts_as_far_and_near_km_0_is_legacy(self):
        with tempfile.TemporaryDirectory() as d:
            r = Run(d)
            r.rx("A", LOC_C, [jt9(S0, 1000, "K2XYZ W1ABC -05"), jt9(slot(1), 1000, "K2XYZ N3QQ -07")])
            r.spots += [spot("W1ABC", S0, 1000, rl=""), spot("N3QQ", slot(1), 1000)]  # second: 0 km away
            self.assertEqual([x["tier"] for x in r.score("--xconf", "off")["A"]], ["slot", "active"])
            self.assertEqual([x["tier"] for x in r.score("--xconf", "off", "--near-km", "0")["A"]], ["slot", "slot"])


class XconfTier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = Run(self.tmp.name)
        self.a = (50.0, 10.0)

    def tearDown(self):
        self.tmp.cleanup()

    def test_same_text_far_receiver_confirms(self):
        self.r.rx("A", self.a, [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        self.r.rx("B", north(self.a, 300), [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        res = self.r.score()
        self.assertEqual(res["A"][0]["tier"], "xconf")
        self.assertEqual(res["A"][0]["xconf_n"], "1")

    def test_confirmer_closer_than_50_km_does_not_count(self):
        self.r.rx("A", self.a, [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        self.r.rx("B", north(self.a, 49.9), [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        self.assertEqual(self.r.score()["A"][0]["tier"], "unconf")

    def test_unresolved_hash_matches(self):
        self.r.rx("A", self.a, [jt9(S0, 1000, "<...> W1ABC -10")])
        self.r.rx("B", north(self.a, 300), [jt9(S0, 1000, "<K2XYZ> W1ABC -10")])
        row = self.r.score()["A"][0]
        self.assertEqual((row["tier"], row["xconf_n"]), ("xconf", "1"))

    def test_two_messages_from_one_sender_in_a_slot(self):
        """B decoded the sender's other stream: same sender, different text, so no xconf."""
        self.r.rx("A", self.a, [jt9(S0, 1000, "CQ W1ABC FN42")])
        self.r.rx("B", north(self.a, 300), [jt9(S0, 1600, "K2XYZ W1ABC -05")])
        self.assertEqual(self.r.score()["A"][0]["tier"], "unconf")

    def test_frequency_and_dt_tolerances(self):
        """±50 Hz; DT within 0.5 s of the pair's median difference (here 0.0)."""
        lines_a, lines_b = [], []
        for k in range(10):  # the pair's DT difference is 0.0
            lines_a.append(jt9(slot(k), 500 + 10 * k, f"K{k}AA W1ABC -05"))
            lines_b.append(jt9(slot(k), 500 + 10 * k, f"K{k}AA W1ABC -05"))
        lines_a += [jt9(slot(10), 1000, "K2XYZ N3QQ -01"), jt9(slot(11), 1000, "K2XYZ N4QQ -01"),
                    jt9(slot(12), 1000, "K2XYZ N5QQ -01", dt=0.2), jt9(slot(13), 1000, "K2XYZ N6QQ -01", dt=0.2),
                    jt9(slot(14), 1000, "K2XYZ N7QQ -01", dt=0.3)]
        lines_b += [jt9(slot(10), 1050, "K2XYZ N3QQ -01"), jt9(slot(11), 1051, "K2XYZ N4QQ -01"),
                    jt9(slot(12), 1000, "K2XYZ N5QQ -01", dt=0.7), jt9(slot(13), 1000, "K2XYZ N6QQ -01", dt=0.8),
                    jt9(slot(14), 1000, "K2XYZ N7QQ -01", dt=0.8)]  # 0.8 - 0.3 = 0.5000000000000001 in floats
        self.r.rx("A", self.a, lines_a)
        self.r.rx("B", north(self.a, 300), lines_b)
        t = tiers(self.r.score()["A"])
        self.assertEqual(t[(slot(10), "K2XYZ N3QQ -01")], "xconf")   # 50 Hz: inside
        self.assertEqual(t[(slot(11), "K2XYZ N4QQ -01")], "unconf")  # 51 Hz: outside
        self.assertEqual(t[(slot(12), "K2XYZ N5QQ -01")], "xconf")   # DT 0.5: inside
        self.assertEqual(t[(slot(13), "K2XYZ N6QQ -01")], "unconf")  # DT 0.6: outside
        self.assertEqual(t[(slot(14), "K2XYZ N7QQ -01")], "xconf")   # DT 0.5, rounding up: still inside

    def test_a_priori_and_k1abc_confirmers_are_ignored(self):
        self.r.rx("A", self.a, [jt9(S0, 1000, "CQ W1ABC FN42"), jt9(S0, 1500, "K1ABC W1ABC -05")])
        self.r.rx("B", north(self.a, 300), [jt9(S0, 1000, "CQ W1ABC FN42", mark="a1"),
                                            jt9(S0, 1500, "K1ABC W1ABC -05")])
        t = tiers(self.r.score()["A"])
        self.assertEqual(t[(S0, "CQ W1ABC FN42")], "unconf")
        self.assertEqual(t[(S0, "K1ABC W1ABC -05")], "unconf")

    def test_openwebrx_confirms_but_never_a_cq(self):
        self.r.rx("A", self.a, [jt9(S0, 1000, "CQ W1ABC FN42"), jt9(S0, 1500, "K2XYZ N3QQ -05")])
        self.r.owrx("O", north(self.a, 300), [(S0, 1000, "CQ W1ABC FN42", 0.2), (S0, 1500, "K2XYZ N3QQ -05", 0.2)])
        t = tiers(self.r.score()["A"])
        self.assertEqual(t[(S0, "CQ W1ABC FN42")], "unconf")
        self.assertEqual(t[(S0, "K2XYZ N3QQ -05")], "xconf")

    def test_slot_beats_xconf_and_unconf_stays_if_nobody_else_has_it(self):
        self.r.rx("A", self.a, [jt9(S0, 1000, "K2XYZ W1ABC -05"), jt9(S0, 1500, "K2XYZ N3QQ -05")])
        self.r.rx("B", north(self.a, 300), [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        self.r.spots.append(spot("W1ABC", S0, 1000, rl="FN42"))
        t = tiers(self.r.score()["A"])
        self.assertEqual(t[(S0, "K2XYZ W1ABC -05")], "slot")
        self.assertEqual(t[(S0, "K2XYZ N3QQ -05")], "unconf")

    def test_pool_tags_count_a_receiver_once_and_skip_its_prior_decodes(self):
        self.r.rx("A", self.a, [jt9(S0, 1000, "K2XYZ W1ABC -05"), jt9(S0, 1500, "K2XYZ N3QQ -05")])
        bdir = self.r.rx("B", north(self.a, 300), [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        write(os.path.join(bdir, "decodes_nn.txt"), f"{S0}\t1000.0\t0.2\tbp0\tK2XYZ W1ABC -05\n"
                                                    f"{S0}\t1500.0\t0.2\tosd_cx0\tK2XYZ N3QQ -05\n")
        t = {(r["slot"], r["text"]): (r["tier"], r["xconf_n"]) for r in self.r.score("--pool-tags", "jt9,nn")["A"]}
        self.assertEqual(t[(S0, "K2XYZ W1ABC -05")], ("xconf", "1"))  # jt9 and nn on B: one receiver
        self.assertEqual(t[(S0, "K2XYZ N3QQ -05")], ("unconf", "0"))  # only B's context decode has it

    def test_xconf_off_has_no_column(self):
        self.r.rx("A", self.a, [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        self.r.rx("B", north(self.a, 300), [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        row = self.r.score("--xconf", "off")["A"][0]
        self.assertEqual(row["tier"], "unconf")
        self.assertNotIn("xconf_n", row)

    def test_xconf_from_another_run(self):
        other = Run(self.tmp.name, "run_b")
        other.rx("B", north(self.a, 300), [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        other.score("--xconf", "off")  # writes its spots file
        self.r.rx("A", self.a, [jt9(S0, 1000, "K2XYZ W1ABC -05")])
        self.assertEqual(self.r.score()["A"][0]["tier"], "unconf")
        self.assertEqual(self.r.score("--xconf-from", other.dir)["A"][0]["tier"], "xconf")


class XconfStrict(unittest.TestCase):
    """The scored decoder `x` on A; jt9 (A's decodes.txt) is the other decoder; B confirms."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = Run(self.tmp.name)
        self.a = (50.0, 10.0)
        # 12 shared decodes fix the (x, B) pair: frequency difference +3 Hz, DT difference +0.1 s
        self.x, self.jt9, self.b = [], [], []
        for k in range(12):
            text = f"K{k}AA W1ABC -05"
            self.x.append(jt9(slot(k), 500 + 10 * k, text, dt=0.2))
            self.jt9.append(jt9(slot(k), 500 + 10 * k, text, dt=0.2))
            self.b.append(jt9(slot(k), 503 + 10 * k, text, dt=0.3))

    def tearDown(self):
        self.tmp.cleanup()

    def run_strict(self, x_extra, b_extra, **b_files):
        d = self.r.rx("A", self.a, self.jt9)
        write(os.path.join(d, "decodes_x.txt"), "".join(l + "\n" for l in self.x + x_extra))
        self.r.rx("B", north(self.a, 300), self.b + b_extra, **b_files)
        return {(r["slot"], r["text"]): r for r in self.r.score("--others", "jt9", "--tag", "x",
                                                                    "--decodes", os.path.join(self.r.dir, "recordings"),
                                                                    tag="x")["A"]}

    def test_shared_decodes_are_not_exclusive(self):
        rows = self.run_strict([], [])
        self.assertTrue(all(r["excl"] == "0" for r in rows.values()))
        self.assertTrue(all(r["tier"] == "xconf" for r in rows.values()))

    def test_tolerance_edges(self):
        s = slot(5)  # inside the pair's 6-min DT window
        x = [jt9(s, 1000, "K2XYZ N1QQ -01", dt=0.2), jt9(s, 1100, "K2XYZ N2QQ -01", dt=0.2),
             jt9(s, 1200, "K2XYZ N3QQ -01", dt=0.2), jt9(s, 1300, "K2XYZ N4QQ -01", dt=0.2),
             jt9(s, 1400, "K2XYZ N5QQ -01", dt=0.5)]
        b = [jt9(s, 1007, "K2XYZ N1QQ -01", dt=0.3),   # df 7 = 3 + 4: inside
             jt9(s, 1108, "K2XYZ N2QQ -01", dt=0.3),   # df 8 = 3 + 5: outside
             jt9(s, 1203, "K2XYZ N3QQ -01", dt=0.5),   # dDT 0.3 = 0.1 + 0.2: inside
             jt9(s, 1303, "K2XYZ N4QQ -01", dt=0.6),   # dDT 0.4 = 0.1 + 0.3: outside
             jt9(s, 1403, "K2XYZ N5QQ -01", dt=0.8)]   # dDT 0.8 - 0.5 = 0.30000000000000004: inside
        rows = self.run_strict(x, b)
        got = {t: (rows[(s, t)]["excl"], rows[(s, t)]["tier"], rows[(s, t)]["base_tier"])
               for t in ("K2XYZ N1QQ -01", "K2XYZ N2QQ -01", "K2XYZ N3QQ -01", "K2XYZ N4QQ -01", "K2XYZ N5QQ -01")}
        self.assertEqual(got["K2XYZ N1QQ -01"], ("1", "xconf-strict", "xconf"))
        self.assertEqual(got["K2XYZ N2QQ -01"], ("1", "unconfirmable", "xconf"))  # loose xconf, not strict
        self.assertEqual(got["K2XYZ N3QQ -01"], ("1", "xconf-strict", "xconf"))
        self.assertEqual(got["K2XYZ N4QQ -01"], ("1", "unconfirmable", "xconf"))
        self.assertEqual(got["K2XYZ N5QQ -01"], ("1", "xconf-strict", "xconf"))

    def test_slot_alone_does_not_confirm_an_exclusive(self):
        s = slot(5)
        self.r.spots.append(spot("N7QQ", s, 1000, rl="FN42"))
        rows = self.run_strict([jt9(s, 1000, "K2XYZ N7QQ -01")], [])
        row = rows[(s, "K2XYZ N7QQ -01")]
        self.assertEqual((row["excl"], row["tier"], row["base_tier"]), ("1", "unconfirmable", "slot"))

    def test_zero_filled_gap_slot_is_skipped(self):
        s = slot(5)
        t = V.slot_t(s) + 10
        rows = self.run_strict([jt9(s, 1000, "K2XYZ N1QQ -01")], [jt9(s, 1003, "K2XYZ N1QQ -01", dt=0.3)],
                               kiwi_info__json={"gaps": [[t, 512]]})
        self.assertEqual(rows[(s, "K2XYZ N1QQ -01")]["tier"], "unconfirmable")

    def test_window_follows_drift(self):
        """B's DT drifts 0.1 s per 2-min block; a whole-run median would reject the late slots."""
        self.x, self.jt9, self.b = [], [], []
        for k in range(48):  # 12 minutes
            text = f"K{k}AA W1ABC -05"
            drift = round(0.1 * (k // 8), 1)
            self.x.append(jt9(slot(k), 500 + 10 * k, text, dt=0.2))
            self.jt9.append(jt9(slot(k), 500 + 10 * k, text, dt=0.2))
            self.b.append(jt9(slot(k), 503 + 10 * k, text, dt=0.3 + drift))
        s = slot(47)
        rows = self.run_strict([jt9(s, 2000, "K2XYZ N1QQ -01", dt=0.2)], [jt9(s, 2003, "K2XYZ N1QQ -01", dt=0.8)])
        self.assertEqual(rows[(s, "K2XYZ N1QQ -01")]["tier"], "xconf-strict")


class SetScoring(unittest.TestCase):
    def test_only_scored_slots_and_lead_in_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            r = Run(d, "runx")
            r.rx("A", (50.0, 10.0), [jt9(slot(k), 1000, f"K{k}AA W1ABC -05") for k in range(14)])
            setf = os.path.join(d, "small-t.txt")
            write(setf, f"# set small-t seed=1\nrunx A {slot(2)}\nother B {slot(0)}\n")
            rows = r.score("--set", setf, "--run", "runx")["A"]
            self.assertEqual(sorted({x["slot"] for x in rows}), [slot(k) for k in range(2, 10)])

    def test_bad_lines_are_errors(self):
        with tempfile.TemporaryDirectory() as d:
            for content in ("runx A 261117_120007\n", "runx A\n"):
                p = os.path.join(d, "bad.txt")
                write(p, content)
                with self.assertRaises(SystemExit):
                    V.load_set(p)


class OpenWebRXCountedOnce(unittest.TestCase):
    @unittest.skip("not implemented: an instance's PSK Reporter upload callsign isn't public, so its uploads "
                   "can't be linked to its stream (PLAN.md 2b). It changes confirmer counts, never the tier.")
    def test_stream_and_uploads_count_once(self):
        pass


if __name__ == "__main__":
    unittest.main()
