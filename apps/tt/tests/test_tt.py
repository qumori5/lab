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

    def run_tt(self, now, *args, code=0, stdin="", extra=None):
        env = dict(os.environ, TT_FILE=self.file, TT_NOW=f"2026-12-11T{now}:00",
                   TT_CONFIG=os.path.join(self.d.name, "ttrc"))
        env.pop("TT_WARN_HOURS", None)
        env.update(extra or {})
        r = subprocess.run([sys.executable, TT, *args], env=env,
                           capture_output=True, text=True, input=stdin)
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

    def test_watch_without_goal_has_no_goal_line(self):
        self.run_tt("09:00", "資料")
        out, _ = self.run_tt("09:12", "-w")
        self.assertIn("資料", out)
        self.assertNotIn("%", out)
        self.assertNotIn("goal", out)
        self.run_tt("09:30", "stop")
        out, _ = self.run_tt("09:31", "-w")
        self.assertIn("idle", out)

    def test_start_with_goal_and_watch(self):
        out, _ = self.run_tt("09:00", "資料", "-g", "24", "-w")
        self.assertTrue(out.startswith("on   09:00  資料  (goal 24m)\n"))
        self.assertIn("0%", out)
        out, _ = self.run_tt("09:12", "-w")
        self.assertIn("50%", out)
        self.assertIn("left 0:12:00", out)
        out, _ = self.run_tt("09:29", "-w")
        self.assertIn("over +0:05:00", out)

    def test_goal_set_change_remove_on_running_task(self):
        self.run_tt("09:00", "a")
        out, _ = self.run_tt("09:10", "-g", "40")
        self.assertEqual(out, "on   09:00-  10m  a  (goal 40m)\n")
        out, _ = self.run_tt("09:10", "-g", "1h30m", "-w")
        self.assertIn("goal 1h30m  left 1:20:00", out)
        out, _ = self.run_tt("09:10", "-g", "0")
        self.assertEqual(out, "on   09:00-  10m  a\n")
        with open(self.file, encoding="utf-8") as f:
            self.assertEqual(f.read(), "2026-12-11T09:00:00\t\ta\n")

    def test_goal_is_kept_after_stop_and_ls(self):
        self.run_tt("09:00", "-g", "25", "a")
        self.run_tt("09:10", "off")
        with open(self.file, encoding="utf-8") as f:
            self.assertTrue(f.read().endswith("\ta\t25\n"))
        out, _ = self.run_tt("09:10", "ls")
        self.assertIn("-- 1 task  10m", out)

    def test_goal_errors(self):
        self.run_tt("09:00", "-g", "25", code=1)          # not running
        self.run_tt("09:00", "a", "-g", "x", code=1)
        self.assertFalse(os.path.exists(self.file))
        self.run_tt("09:00", "on", code=1)

    def test_watch_blocks_fill(self):
        self.run_tt("09:00", "a")
        for now, done in (("09:00", 0), ("09:30", 10), ("09:59", 19), ("10:00", 0)):
            out, _ = self.run_tt(now, "-w", extra={"TT_WARN_HOURS": "9"})
            bar = out.splitlines()[-1]
            self.assertEqual(bar.count("▉"), done, now)        # 20 blocks,
            self.assertEqual(bar.count("░"), (20 - done) * 2, now)  # 2 columns each

    def test_watch_clock_and_bar_have_the_same_width(self):
        self.run_tt("09:00", "a")
        for blocks in (None, 12, 20, 30, 60):
            for size in (1, 2, 3):
                line = f"bar_blocks = {blocks}\n" if blocks else ""
                self.write_config(f"{line}watch_size = {size}\n")
                out, _ = self.run_tt("09:30", "-w")
                lines = out.splitlines()
                rows = 10 if size == 3 and len(lines) > 10 else 5
                widths = {len(x) for x in lines[2:2 + rows]} | {len(lines[-1])}
                self.assertEqual(len(widths), 1, (blocks, size, widths))

    def test_watch_config(self):
        self.write_config("bar_blocks = 20\nbar_height = 2\nwatch_size = 3\ncolor = orange\n")
        self.run_tt("09:00", "a")
        out, _ = self.run_tt("09:30", "-w")
        lines = out.splitlines()
        self.assertEqual(lines[-1], lines[-2])
        self.assertEqual(lines[-1].count("▉"), 10)
        self.assertNotIn("\033", out)  # no color codes when piped
        for bad in ("color = plaid", "color = 256", "watch_size = 4", "bar_blocks = 0"):
            self.write_config(bad + "\n")
            _, err = self.run_tt("09:30", "-w", code=1)
            self.assertIn("bad ", err)

    def test_watch_is_a_task_name(self):
        out, _ = self.run_tt("09:00", "watch")
        self.assertEqual(out, "on   09:00  watch\n")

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

    def test_ls_oldest_first_keeps_newest_n(self):
        for h, w in [("09:00", "a"), ("10:00", "b"), ("11:00", "c")]:
            self.run_tt(h, w)
        self.run_tt("12:00", "stop")
        out, _ = self.run_tt("12:00", "ls", "-n", "2")
        rows = out.splitlines()[:2]
        self.assertTrue(rows[0].endswith("b") and rows[1].endswith("c"))
        out, _ = self.run_tt("12:00", "ls", "-n", "2", "-r")
        rows = out.splitlines()[:2]
        self.assertTrue(rows[0].endswith("c") and rows[1].endswith("b"))

    def test_sort_by_dur(self):
        self.run_tt("09:00", "short")
        self.run_tt("09:10", "long")
        self.run_tt("10:10", "stop")
        out, _ = self.run_tt("10:10", "ls", "-s", "dur")
        self.assertTrue(out.splitlines()[0].endswith("long"))
        out, _ = self.run_tt("10:10", "ls", "-s", "dur", "-r")
        self.assertTrue(out.splitlines()[0].endswith("short"))

    def seed(self):
        with open(self.file, "w", encoding="utf-8") as f:
            f.write("2026-12-09T09:00:00\t2026-12-09T10:00:00\tメール返信\n"
                    "2026-12-10T09:00:00\t2026-12-10T09:30:00\tメール確認\n"
                    "2026-12-10T10:00:00\t2026-12-10T12:00:00\t資料\n"
                    "2026-12-11T09:00:00\t2026-12-11T09:30:00\tメール返信\n")

    def test_stats_by_day_with_search(self):
        self.seed()
        out, _ = self.run_tt("20:00", "stats", "メール")
        lines = out.splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[0].startswith("12-11  "))  # newest first
        self.assertTrue(lines[2].startswith("12-09  "))
        self.assertIn("1h00m", lines[2])
        self.assertEqual(lines[-1], "-- 3 tasks  2h00m  avg 40m")

    def test_stats_by_name_sorted_by_total(self):
        self.seed()
        out, _ = self.run_tt("20:00", "stats", "-b", "name")
        lines = out.splitlines()
        self.assertTrue(lines[0].endswith("資料"))
        self.assertTrue(lines[1].endswith("メール返信"))
        self.assertIn("2x", lines[1])
        self.assertIn("1h30m", lines[1])

    def test_stats_month_and_limit(self):
        self.seed()
        out, _ = self.run_tt("20:00", "stats", "-b", "month")
        self.assertTrue(out.startswith("2026-12"))
        out, _ = self.run_tt("20:00", "stats", "-n", "1")
        self.assertEqual(len(out.splitlines()), 2)
        self.assertIn("3 groups", out)

    def test_rm_asks_then_deletes_latest(self):
        self.seed()
        out, _ = self.run_tt("20:00", "rm", stdin="n\n")
        self.assertIn("kept", out)
        out, _ = self.run_tt("20:00", "ls")
        self.assertIn("-- 4 tasks", out)
        out, _ = self.run_tt("20:00", "rm", stdin="y\n")
        self.assertIn("12-11", out)
        self.assertIn("removed", out)
        out, _ = self.run_tt("20:00", "ls")
        self.assertIn("-- 3 tasks", out)

    def test_rm_yes_and_eof_keeps(self):
        self.seed()
        out, _ = self.run_tt("20:00", "rm", "-y")
        self.assertIn("removed", out)
        out, _ = self.run_tt("20:00", "rm")              # no input -> keep
        self.assertIn("kept", out)

    def test_rm_empty_log(self):
        self.run_tt("20:00", "rm", "-y", code=1)

    def write_config(self, text):
        with open(os.path.join(self.d.name, "ttrc"), "w", encoding="utf-8") as f:
            f.write(text)

    def test_config_sets_log_file(self):
        path = os.path.join(self.d.name, "with space.tsv")
        self.write_config(f"# comment\nfile = {path}\n")
        self.run_tt("09:00", "a", extra={"TT_FILE": ""})
        self.assertTrue(os.path.exists(path))
        self.assertFalse(os.path.exists(self.file))

    def test_env_wins_over_config(self):
        path = os.path.join(self.d.name, "conf.tsv")
        self.write_config(f"file = {path}\n")
        self.run_tt("09:00", "a")
        self.assertTrue(os.path.exists(self.file))
        self.assertFalse(os.path.exists(path))

    def test_config_warn_hours(self):
        self.write_config("warn_hours = 20\n")
        self.run_tt("09:00", "a")
        _, err = self.run_tt("20:00")
        self.assertEqual(err, "")

    def test_bad_config_or_missing_folder_is_an_error(self):
        self.write_config("fil = x\n")
        _, err = self.run_tt("09:00", "a", code=1)
        self.assertIn("bad config", err)
        self.write_config("")
        missing = os.path.join(self.d.name, "no", "log.tsv")
        _, err = self.run_tt("09:00", code=1, extra={"TT_FILE": missing})
        self.assertIn("no such folder", err)

    def test_help(self):
        for args in (["-h"], ["--help"]):
            out, _ = self.run_tt("20:00", *args)
            self.assertIn("usage:", out)
        out, _ = self.run_tt("20:00", "-h", "jp")
        self.assertIn("使い方", out)
        self.assertFalse(os.path.exists(self.file))

    def test_on_off_and_aliases(self):
        for on, off in (("on", "off"), ("start", "end"), ("on", "stop")):
            out, _ = self.run_tt("09:00", on, "a")
            self.assertEqual(out, "on   09:00  a\n")
            out, _ = self.run_tt("09:10", off)
            self.assertEqual(out, "off  09:00-09:10  10m  a\n")


if __name__ == "__main__":
    unittest.main()
