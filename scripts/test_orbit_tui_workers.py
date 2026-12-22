"""Replay checks for Linux terminal concurrency without starting a terminal."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import verify_orbit_tui_workers as probe


def sample(count):
    stats = dict(logical_cpus=count, workers=count, peak_tasks=count, batches=32, elapsed_us=5,
                 queue_us=5, queue_delivered=1024, queue_after_cancel=769)
    rows = [dict(id="P03", status="pass", observed=f"{20000+count} us"),
            dict(id="N04", status="pass", observed=f"Idle read timed out after {50+count} ms, next byte matched"),
            dict(id="P08", status="blocked", observed=f"32/32 batches, peak {count} concurrent tasks. "
                 "Queue delivered 1024 then 769 after cancellation."),
            dict(id="S06", status="pass", observed="same")]
    return dict(parallel=stats, cases=rows)


class WorkerTests(unittest.TestCase):
    def test_compare_durations_only_after_checking_limits(self):
        data = sample(2)
        original = deepcopy(data)
        self.assertEqual(probe.comparable(data, 2), probe.comparable(sample(1), 1))
        self.assertEqual(data, original)
        for key, value in [("peak_tasks", True), ("logical_cpus", 1), ("batches", 31),
                           ("queue_after_cancel", 768), ("queue_delivered", 1023), ("workers", 3)]:
            with patch.dict(data["parallel"], {key: value}):
                self.assertRaises(ValueError, probe.comparable, data, 2)
        for index, value in [(0, "19999 us"), (1, "Idle read timed out after 49 ms, next byte matched"),
                             (1, "Idle read timed out after 2000 ms, next byte matched"),
                             (1, "Idle read timed out after 50 ms, lost byte"), (2, sample(1)["cases"][2]["observed"])]:
            with patch.dict(data["cases"][index], observed=value):
                self.assertRaises(ValueError, probe.comparable, data, 2)

    @patch.object(probe, "verify")
    def test_replay_checks_session_identity_and_overlap(self, verify):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            apps = {name: root / name for name in ("direct", "packaged")}
            for path in apps.values():
                path.write_bytes(path.name.encode())
            cores = {"1": [0, 0], "5": [0, 1]}
            trials = []
            for label, group in probe.masks(cores).items():
                for side, app in apps.items():
                    path = root / f"{side}-{label}" / "tui.json"
                    path.parent.mkdir()
                    probe.write_json(path, dict(export=sample(len(group))))
                    start = 1 + len(trials)
                    trials.append(dict(side=side, mask=label, start=start, end=start+2, sha256=probe.digest(path),
                                       command=probe.command(app, group)))

            def replay():
                probe.write_json(root / "sessions.json", dict(cores=cores, trials=trials,
                                 paths={s: str(p) for s, p in apps.items()},
                                 binaries={s: probe.digest(p) for s, p in apps.items()}))
                return probe.replay(root, apps)

            self.assertEqual(replay()["peak_sessions"], 2)
            self.assertEqual(verify.call_count, len(trials))
            for key, value in [("start", False), ("end", 1), ("mask", "all"), ("sha256", "0"*64),
                               ("command", trials[1]["command"])]:
                with patch.dict(trials[0], {key: value}):
                    self.assertRaises(ValueError, replay)
            for row in trials:
                row["end"] = row["start"]+1
            self.assertRaises(ValueError, replay)
            trials[0]["end"] += 1
            changed = sample(1)
            changed["cases"][-1]["observed"] = "different"
            path = root / "direct-single/tui.json"
            probe.write_json(path, dict(export=changed))
            trials[0]["sha256"] = probe.digest(path)
            self.assertRaisesRegex(ValueError, "Different case output", replay)


if __name__ == "__main__":
    unittest.main()
