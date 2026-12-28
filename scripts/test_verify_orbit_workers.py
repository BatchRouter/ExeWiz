"""Worker tests need an external count even when the app counters agree."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verify_orbit_workers import check, trials


class WorkerTests(unittest.TestCase):
    def test_available_cpus_can_be_sparse_or_restricted_to_one(self):
        for cpus in ([7], [2, 5], [2, 7, 9, 15]):
            runs = list(trials(cpus))
            self.assertEqual([jobs for _, jobs, seed in runs if seed == 42], list(range(1, 9)))
            self.assertIn(((cpus[-1],), 8, 4294967295), runs)
            for mask, _, _ in runs:
                self.assertEqual(len(mask), len(set(mask)))
                self.assertTrue(set(mask) <= set(cpus))

    def test_reject_inconsistent_reports_and_self_consistent_wrong_cpu_count(self):
        valid = dict(seed=0, selection="P08", running=False,
                     cases=[dict(id="P08", status="blocked", observed="32/32 batches, peak 2 concurrent tasks. Queue delivered 1024 then 769 after cancellation.")],
                     parallel=dict(logical_cpus=2, workers=2, peak_tasks=2, batches=32, queue_us=50, queue_delivered=1024, queue_after_cancel=769, elapsed_us=100))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "load.json"
            path.write_text(json.dumps(valid))
            self.assertEqual(check(path, [2, 7], 8, 0), valid["parallel"])
            for mask, jobs, seed in [([2], 8, 0), ([2, 7], 1, 0), ([2, 7], 8, 42)]:
                with self.assertRaises(ValueError):
                    check(path, mask, jobs, seed)
            for key, value in (("workers", 3), ("peak_tasks", 1), ("batches", 31), ("elapsed_us", True)):
                bad = deepcopy(valid)
                bad["parallel"][key] = value
                path.write_text(json.dumps(bad))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    check(path, [2, 7], 8, 0)
