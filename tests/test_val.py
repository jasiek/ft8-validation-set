"""Unit tests for tools/val.py's planner helpers (PLAN.md 3a). Stdlib only: python3 -m unittest discover tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import val as V  # noqa: E402
import verify  # noqa: E402
import sets  # noqa: E402
from sets import continent  # noqa: E402

KM_PER_DEG_LAT = V.km((0.0, 0.0), (1.0, 0.0))


def rx(name, lat, lon):
    return {"url": f"http://{name}/", "lat": lat, "lon": lon}


class LocationCheck(unittest.TestCase):
    def test_needs_two_decimals(self):
        self.assertFalse(V.location_ok(52.5, 13.38, "JO62QM")[0])
        self.assertFalse(V.location_ok(52.52, 13.4, "JO62QM")[0])

    def test_factory_default_and_missing_grid(self):
        self.assertFalse(V.location_ok(52.52, 13.38, "RF82ci")[0])
        self.assertFalse(V.location_ok(52.52, 13.38, "")[0])
        self.assertFalse(V.location_ok(52.52, 13.38, None)[0])

    def test_inside_and_outside_the_square(self):
        c = verify.locator_latlon("JO62QM")
        self.assertTrue(V.location_ok(round(c[0], 2), round(c[1], 2), "JO62QM")[0])
        # 6-char square is ~4.6 x 5.6 km; its half-diagonal plus 10 km is ~13.6 km
        far = round(c[0] + 20 / KM_PER_DEG_LAT, 3)
        self.assertFalse(V.location_ok(far, round(c[1], 3), "JO62QM")[0])
        near = round(c[0] + 12 / KM_PER_DEG_LAT, 3)
        self.assertTrue(V.location_ok(near, round(c[1], 3), "JO62QM")[0])

    def test_4_char_grid_is_looser(self):
        c = verify.locator_latlon("JO62")
        self.assertTrue(V.location_ok(round(c[0] + 0.41, 2), round(c[1] + 0.93, 2), "JO62")[0])  # ~77 km off
        self.assertFalse(V.location_ok(round(c[0] + 0.41, 2), round(c[1] + 0.93, 2), "JO62QM")[0])


class Grouping(unittest.TestCase):
    def test_pairs_50_to_1500_km(self):
        a = rx("a", 50.0, 10.0)
        b_close = rx("b", 50.0 + 40 / KM_PER_DEG_LAT, 10.0)   # 40 km from a
        c = rx("c", 50.0 + 200 / KM_PER_DEG_LAT, 10.0)        # 200 km from a
        d = rx("d", 50.0 + 400 / KM_PER_DEG_LAT, 10.0)        # 400 km
        e_far = rx("e", 50.0 + 1750 / KM_PER_DEG_LAT, 10.0)   # 1750 km from a, 1550 from c: fits only with d
        g = V.best_group([(30, a), (29, b_close), (20, c), (10, d), (40, e_far)], n_max=4)
        urls = {r["url"] for r in g}
        self.assertEqual(len(g), 3)
        self.assertNotIn("http://e/", urls)  # no third receiver within 1,500 km of e and of its partner
        self.assertFalse({"http://a/", "http://b/"} <= urls)  # too close together
        for i, x in enumerate(g):
            for y in g[i + 1:]:
                self.assertGreaterEqual(V.km((x["lat"], x["lon"]), (y["lat"], y["lon"])), V.NEAR_KM)
                self.assertLessEqual(V.km((x["lat"], x["lon"]), (y["lat"], y["lon"])), V.FAR_KM)

    def test_fewer_than_three_fits_gives_nothing(self):
        a, b = rx("a", 50.0, 10.0), rx("b", 52.0, 10.0)
        self.assertEqual(V.best_group([(10, a), (9, b)]), [])
        self.assertEqual(len(V.best_group([(10, a), (9, b)], n_min=1)), 2)


class Exclusion(unittest.TestCase):
    def test_url_and_cell(self):
        banned = {(52.5, 13.4), "http://kiwi.example.org:8073/"}
        self.assertTrue(V.is_banned(banned, "HTTP://Kiwi.Example.org:8073", 0.0, 0.0))  # url, normalised
        self.assertTrue(V.is_banned(banned, "http://other/", 52.54, 13.36))  # same 0.1-degree cell
        self.assertFalse(V.is_banned(banned, "http://other/", 52.56, 13.36))

    def test_committed_list_has_runs_1_to_4_and_training(self):
        sites = V.excluded_sites()
        self.assertGreaterEqual(len(sites), 63)


class Continent(unittest.TestCase):
    def test_examples(self):
        for (lat, lon), want in (((52.5, 13.4), "EU"), ((40.7, -74.0), "NA"), ((-23.5, -46.6), "SA"),
                                 ((35.7, 139.7), "AS"), ((-33.9, 151.2), "OC"), ((-26.2, 28.0), "AF"),
                                 ((28.1, -15.4), "AF")):
            self.assertEqual(continent(lat, lon), want, (lat, lon))

    def test_mediterranean_and_red_sea_edges(self):
        for (lat, lon), want in (((36.75, 3.06), "AF"), ((36.8, 10.18), "AF"), ((35.78, -5.81), "AF"),  # Algiers, Tunis, Tangier
                                 ((31.2, 29.9), "AF"), ((30.04, 31.24), "AF"), ((19.6, 37.2), "AF"),    # Alexandria, Cairo, Port Sudan
                                 ((15.6, 39.45), "AF"), ((11.6, 43.15), "AF"),                         # Massawa, Djibouti
                                 ((36.72, -4.42), "EU"), ((36.14, -5.35), "EU"), ((37.6, -0.98), "EU"),  # Malaga, Gibraltar, Cartagena
                                 ((35.9, 14.5), "EU"), ((35.5, 12.6), "EU"),                           # Malta, Lampedusa
                                 ((31.97, 34.79), "AS"), ((34.76, 32.53), "AS"), ((21.5, 39.2), "AS"),  # Israel, Cyprus, Jeddah
                                 ((15.35, 44.2), "AS"), ((25.29, 51.53), "AS"), ((33.34, 44.39), "AS")):  # Sanaa, Doha, Baghdad
            self.assertEqual(continent(lat, lon), want, (lat, lon))


class Blocks(unittest.TestCase):
    """sets.blocks_of: 2 lead-in + 8 scored slots, back to back, skipping gaps; --until cuts a run short."""
    def make(self, d, n_slots, missing=()):
        import json, tempfile
        run = tempfile.mkdtemp(dir=d)
        sd = os.path.join(run, "recordings", "00_20m_x", "slots")
        os.makedirs(sd)
        json.dump({"band": "20m", "lat": 52.5, "lon": 13.4}, open(os.path.join(sd, "..", "meta.json"), "w"))
        t0 = verify.slot_t("261117_160000")
        for k in range(n_slots):
            if k not in missing:
                name = sets.datetime.fromtimestamp(t0 + 15 * k, sets.timezone.utc).strftime("%y%m%d_%H%M%S")
                open(os.path.join(sd, name + ".flac"), "w").close()
        return run, t0

    def test_cut(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            run, t0 = self.make(d, 120)
            _, bl = sets.blocks_of(run, "00_20m_x")
            self.assertEqual(len(bl), 14)  # (120 - 2) // 8
            self.assertEqual(bl[0]["first"], "261117_160030")
            self.assertEqual(bl[1]["t"] - bl[0]["t"], 8 * 15)
            # a gap at slot 20 kills block 2 (slots 18-27 with lead-in); the next starts at 21 + 2
            run, t0 = self.make(d, 120, missing={20})
            _, bl = sets.blocks_of(run, "00_20m_x")
            self.assertNotIn(t0 + 18 * 15, [b["t"] for b in bl])
            self.assertIn(t0 + 23 * 15, [b["t"] for b in bl])
            # only slots before 16:20:00 (slot 80): blocks end at slot 79 at the latest
            run, t0 = self.make(d, 120)
            _, bl = sets.blocks_of(run, "00_20m_x", until=t0 + 80 * 15)
            self.assertEqual(len(bl), 9)  # scored 2-9, ..., 66-73; 74-81 would cross the cut
            self.assertLess(bl[-1]["t"] + 7 * 15, t0 + 80 * 15)


if __name__ == "__main__":
    unittest.main()
