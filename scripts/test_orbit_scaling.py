"""Replay paired CPU measurements, including missing and inconsistent evidence."""
import ctypes
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import orbit_scaling as cpu


class Measurements(unittest.TestCase):
    def test_windows_filetime_combines_high_words_and_excludes_creation_and_exit(self):
        def fill(handle, *times):
            self.assertEqual(handle, 42)
            for i, pointer in enumerate(times):
                pointer._obj.dwHighDateTime = i
                pointer._obj.dwLowDateTime = 10 + i
            return 1
        with patch.object(ctypes, "WinDLL", create=True) as dll:
            dll.return_value.GetProcessTimes.side_effect = fill
            self.assertEqual(cpu.windows_cpu_ns(Mock(_handle=42)), ((5 << 32) + 25) * 100)

    def test_short_windows_trial_uses_high_resolution_elapsed_time(self):
        # The failed run measured 16 ms around 24.137 ms of actual work.
        with patch.object(cpu, "os", SimpleNamespace(name="nt")), patch.object(cpu.sp, "Popen") as launch, \
                patch.object(cpu, "windows_cpu_ns", return_value=31_250_000), \
                patch.object(cpu.time, "perf_counter_ns", side_effect=[500, 32_825_600]), \
                patch.object(cpu.time, "monotonic_ns", side_effect=[0, 16_000_000]):
            child = launch.return_value.__enter__.return_value
            child.communicate.return_value = (b"", b"")
            child.returncode = 3
            trial = cpu.measure(["orbit.exe"])
            self.assertEqual(trial["wall_ns"], 32_825_100)
            self.assertGreaterEqual(trial["wall_ns"], 24_137_000)
            self.assertEqual(trial["cpu_ns"], 31_250_000)

    def test_balance(self):
        groups = list(cpu.plan())
        self.assertEqual(len(set(name for *_, name in groups)), 36)
        for side in cpu.SIDES:
            first = [mode for _, build, mode, _ in groups if build == side][2::2]
            self.assertEqual(first.count("auto"), 4)
            self.assertEqual(first.count("serial"), 4)

    def test_replay_excludes_warmup_and_rejects_mismatched_trials(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            binaries = {s: dict(name="orbit.exe", sha256=s) for s in cpu.SIDES}
            records = []
            for index, side, mode, name in cpu.plan():
                command = [f"C:/work/{side}/app/orbit.exe", *cpu.arguments(mode, "C:/scaling/" + name)]
                workers = 1 if mode == "serial" else 4
                sample = dict(seed=42, selection="P08", running=False,
                              parallel=dict(logical_cpus=4, workers=workers, peak_tasks=1, batches=32, queue_us=50, queue_delivered=1024, queue_after_cancel=769, elapsed_us=100),
                              cases=[dict(id="P08", status="blocked", observed="32/32 batches, peak 1 concurrent tasks. Queue delivered 1024 then 769 after cancellation.")])
                cpu.write_json(root / name, sample)
                records.append(dict(command=command, exit=3, wall_ns=1000000 if index else 999000000,
                                    cpu_ns=1200000 if mode == "auto" else 900000, report_sha256=cpu.digest(root / name)))
            def replay(trials):
                cpu.write_json(root / "measurements.json", dict(trials=trials, binaries=binaries))
                return cpu.verify(root, binaries, 4)
            result = replay(records)
            for side in cpu.SIDES:
                self.assertEqual(result[side]["auto"], dict(samples=8, workers=4, median_ms=1, batches_ms=0.1, queue_ms=0.05, cpu_per_wall=1.2))
                self.assertEqual(result[side]["serial"]["cpu_per_wall"], 0.9)
            self.assertRaises(ValueError, replay, records[:-1])
            self.assertRaises(ValueError, replay, records[::-1])
            for key, value in (("exit", 0), ("wall_ns", 99999), ("cpu_ns", -1), ("cpu_ns", True),
                               ("report_sha256", "wrong"), ("command", records[-1]["command"])):
                with self.subTest(key=key), patch.dict(records[1], {key: value}):
                    self.assertRaises(ValueError, replay, records)
