"""pskr.capture's tail follows the feed's delay (PLAN.md 3d). A fake MQTT feed; no network."""
import json, os, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import pskr  # noqa: E402


def fake_feed(delay):
    class M:
        def subscribe(self, topics):
            pass

        def messages(self):
            while True:
                time.sleep(0.01)
                yield "t", json.dumps({"sc": "W1ABC", "t_tx": time.time() - 15 - delay, "f": 14075000})
    return M


class Tail(unittest.TestCase):
    def setUp(self):
        self.old = pskr.MQTT, pskr.REPORT_S
        pskr.REPORT_S = 0.2

    def tearDown(self):
        pskr.MQTT, pskr.REPORT_S = self.old

    def run_capture(self, delay, **kw):
        pskr.MQTT = fake_feed(delay)
        with tempfile.TemporaryDirectory() as d:
            st, t0 = {}, time.time()
            pskr.capture(os.path.join(d, "s.jsonl"), 0.5, log=lambda *a: None, stats=st, **kw)
            return time.time() - t0, st

    def test_fixed_duration_without_last_slot(self):
        took, _ = self.run_capture(5.0)
        self.assertLess(took, 0.8)

    def test_tail_grows_with_the_feed_delay(self):
        took, st = self.run_capture(1.5, last_slot_end=time.time(), tail=0.5, max_wait=10)
        self.assertAlmostEqual(st["feed_delay_s"], 1.5, delta=0.1)
        self.assertGreater(took, 1.9)  # tail 0.5 s + delay 1.5 s
        self.assertLess(took, 3.0)

    def test_max_wait_caps_it(self):
        took, _ = self.run_capture(60.0, last_slot_end=time.time(), tail=0.5, max_wait=1.5)
        self.assertLess(took, 2.2)


if __name__ == "__main__":
    unittest.main()
