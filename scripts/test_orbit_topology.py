"""Check Linux topology selection and saved evidence without requiring Linux or a CPU benchmark."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import verify_orbit_topology as probe


class Topology(unittest.TestCase):
    def test_sparse_siblings_and_socket_local_pair(self):
        cores = {"1": [0, 0], "2": [1, 0], "7": [1, 4], "11": [1, 0]}
        self.assertEqual(probe.masks(cores), dict(single=[2], siblings=[2, 11], separate=[2, 7], all=[1, 2, 7, 11]))
        self.assertEqual(probe.masks({"5": [0, 9]}), dict(single=[5], all=[5]))
        self.assertNotIn("siblings", probe.masks({"1": [0, 0], "2": [1, 0]}))
        for bad in ({}, {"1": [-1, 2]}, {"0": [0, True]}):
            with self.assertRaises(ValueError):
                probe.masks(bad)

    def test_replay_rejects_changed_masks_commands_work_and_measurements(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            binaries = {"direct": "one", "packaged": "two"}
            cores = {"1": [0, 0], "3": [0, 1], "5": [0, 0]}
            groups = probe.masks(cores)
            records = []
            for index, label, side, name in probe.trials(groups):
                cmd = probe.command(groups[label], f"/{side}/app/orbit", "/run/" + name)
                count = len(groups[label])
                stats = dict(logical_cpus=count, workers=count, peak_tasks=1, batches=32, queue_us=50, queue_delivered=1024, queue_after_cancel=769, elapsed_us=100)
                row = dict(id="P08", status="blocked", observed="32/32 batches, peak 1 concurrent tasks. Queue delivered 1024 then 769 after cancellation.")
                probe.write_json(folder / name, dict(seed=42, selection="P08", running=False, parallel=stats, cases=[row]))
                records.append(dict(index=index, label=label, side=side, report=name, command=cmd,
                                    exit=3, wall_ns=200000 if index else 999000000, cpu_ns=100000,
                                    executable=binaries[side], sha256=probe.digest(folder / name), **stats))

            def replay():
                probe.write_json(folder / "trials.json", dict(cores=cores, masks=groups, trials=records))
                return probe.verify(folder, binaries)

            self.assertEqual(len(records), 104)
            self.assertEqual(replay()["results"]["direct"]["siblings"],
                             dict(samples=12, median_ms=0.2, batches_ms=0.1, queue_ms=0.05, cpu_per_wall=0.5, peak_tasks=1))
            for key, value in [("cpu_ns", -1), ("wall_ns", 99999), ("command", records[-1]["command"]),
                               ("peak_tasks", 4), ("sha256", "bad"), ("exit", 0), ("label", "wrong")]:
                with self.subTest(key=key), patch.dict(records[0], {key: value}):
                    self.assertRaises(ValueError, replay)
            with patch.dict(groups, siblings=[1, 3]):
                self.assertRaises(ValueError, replay)
            records.pop()
            self.assertRaises(ValueError, replay)
