import os
import subprocess
import sys
import tempfile
import unittest

TT = os.path.join(os.path.dirname(__file__), "..", "tt")


class TestTT(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.d.name, "log.tsv")

    def tearDown(self):
        self.d.cleanup()

    def run_tt(self, now, *args, code=0):
        env = dict(os.environ, TT_FILE=self.file, TT_NOW=f"2026-12-11T{now}:00")
        r = subprocess.run([sys.executable, TT, *args], env=env,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stderr)
        return r.stdout, r.stderr

    def test_start_stop(self):
        out, _ = self.run_tt("14:32", "メール返信")
        self.assertEqual(out, "on   14:32  メール返信\n")
        out, _ = self.run_tt("15:10", "stop")
        self.assertEqual(out, "off  14:32-15:10  38m  メール返信\n")

    def test_auto_close_on_switch_is_silent(self):
        self.run_tt("09:00", "a")
        out, _ = self.run_tt("10:05", "b")
        self.assertEqual(out, "on   10:05  b\n")
        out, _ = self.run_tt("10:30", "ls", "-s", "name")
        self.assertIn("09:00-10:05", out)
        self.assertIn("-- 2 tasks  1h30m  avg 45m", out)

    def test_stop_at_and_not_running(self):
        self.run_tt("09:00", "a")
        out, _ = self.run_tt("20:00", "stop", "--at", "10:30")
        self.assertEqual(out, "off  09:00-10:30  1h30m  a\n")
        self.run_tt("20:00", "stop", code=1)

    def test_warn_when_long(self):
        self.run_tt("09:00", "a")
        _, err = self.run_tt("20:00")
        self.assertIn("warn", err)
        _, err = self.run_tt("09:30")
        self.assertEqual(err, "")

    def test_search_and_summary_covers_all_matches(self):
        for i, (t, w) in enumerate([("09:00", "メール返信"), ("10:00", "資料"),
                                   ("11:00", "メール確認")]):
            self.run_tt(t, w)
        self.run_tt("12:00", "stop")
        out, _ = self.run_tt("12:00", "ls", "メール", "-n", "1")
        self.assertEqual(len(out.splitlines()), 2)
        self.assertIn("-- 2 tasks  2h00m  avg 1h00m  (showing 1)", out)

    def test_sort_by_dur(self):
        self.run_tt("09:00", "short")
        self.run_tt("09:10", "long")
        self.run_tt("10:10", "stop")
        out, _ = self.run_tt("10:10", "ls", "-s", "dur")
        self.assertTrue(out.splitlines()[0].endswith("long"))
        out, _ = self.run_tt("10:10", "ls", "-s", "dur", "-r")
        self.assertTrue(out.splitlines()[0].endswith("short"))


if __name__ == "__main__":
    unittest.main()
