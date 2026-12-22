"""The terminal verifier consumes local files. It never runs programs from the evidence."""
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

import orbit_terminal as terminal
import orbit_tui as tui


class TerminalTests(unittest.TestCase):
    def evidence(self, root, windows):
        name = "orbit.exe" if windows else "orbit"
        exe = "/path/app/" + name
        binary = dict(name=name, target="windows-arm64" if windows else "linux-x64", sha256="a"*64)
        recipe = dict(build=[], run=[exe], installed_sha256=binary["sha256"])
        terminal.write_json(root / "local.json", recipe)
        doc = dict(binary=binary, package="b"*64, runner="c"*64, trials={})
        for mode in terminal.MODES:
            cwd = root / mode / "Caller Å雪 🧭"
            (cwd / "saved results").mkdir(parents=True)
            data = terminal.fixture(42)
            (cwd / terminal.FILE[1]).write_bytes(data)
            (cwd / terminal.FILE[2]).write_bytes(terminal.oracle(data))
            terminal.write_json(cwd / terminal.REPORT[-1], dict(selection="P05", running=False,
                                                               cases=[dict(id="P05", status="pending")]))
            tool = "/bin/ewiz.exe" if windows else "/bin/ewiz"
            cmd = [exe] if mode == "native" else [
                tool, "lab", "run-project", "/Orbit-cpp.ewz", "--sha256", doc["package"],
                "--recipe", "/local.json", "--"]
            stop = dict(ready="34310a" if windows else "34310d0a", exit=0xc000013a if windows else -2,
                        clients=2 if windows and mode == "ewz" else 1, remaining=0)
            doc["trials"][mode] = dict(command=cmd, events=terminal.expected(windows), interrupt=stop)
        return doc

    def test_require_both_callers_and_all_exchanges(self):
        for windows in (True, False):
            with self.subTest(windows=windows), TemporaryDirectory() as work:
                root = Path(work)
                doc = self.evidence(root, windows)

                def replay(data):
                    terminal.write_json(root / "exchanges.json", data)
                    return terminal.verify(root, doc["binary"], doc["package"], doc["runner"])

                self.assertEqual(replay(doc)["exchanges"], 20)
                for bad in (dict(doc, package="f"*64), dict(doc, runner="f"*64), dict(doc, trials={})):
                    with self.assertRaises(ValueError):
                        replay(bad)
                for mode in terminal.MODES:
                    for case in range(10):
                        bad = deepcopy(doc)
                        bad["trials"][mode]["events"][case]["stdout_hex"] += "00"
                        with self.assertRaises(ValueError):
                            replay(bad)
                    for key, value in (("ready", ""), ("exit", 0), ("remaining", 1), ("clients", True)):
                        bad = deepcopy(doc)
                        bad["trials"][mode]["interrupt"][key] = value
                        with self.assertRaises(ValueError):
                            replay(bad)
                (root / "ewz" / "Caller Å雪 🧭" / terminal.FILE[2]).write_bytes(b"partial")
                with self.assertRaisesRegex(ValueError, "transformed bytes"):
                    replay(doc)


    def test_console_reads_characters_and_attributes_in_one_rectangle(self):
        console = object.__new__(tui.Console)
        console.active = lambda: nullcontext(123)
        console.info = lambda handle: [80, 25, 0, 0, 7, 4, 3, 11, 4, 80, 25]
        console.kernel = Mock()

        def read(handle, cells, size, origin, region):
            self.assertEqual((handle, size, origin, list(region)), (123, 8 | (2 << 16), 0, [4, 3, 11, 4]))
            for i, char in enumerate("  B01   > B02   "):
                cells[i] = ord(char) | ((7 if i < 8 else 11) << 16)
            return True

        console.kernel.ReadConsoleOutputW.side_effect = read
        self.assertEqual(console.screen(), (["  B01", "> B02"], [1]))
        self.assertEqual(len(console.kernel.mock_calls), 1)

        def clipped(handle, cells, size, origin, region):
            region[2] -= 1
            return True

        console.kernel.ReadConsoleOutputW.side_effect = clipped
        self.assertRaisesRegex(ValueError, "Incomplete private console frame", console.screen)

    def test_screen_replay_requires_navigation_and_restoration(self):
        titles = ["B01", "B02", "B01", "R10", "R10", "R09", "R09", "B01", "B01", "B01", "B01"]
        names = {case: item[1] for case, item in tui.catalog().items()}
        names.update(S01="Save and reload", S02="Save boundaries")
        lines = [case + "  " + name for case, name in names.items()]
        rows = [dict(id=case, status="pending" if case in ("P06", "G07") else "pass") for case in names]
        frames = []
        for i, case in enumerate(titles):
            label = "> " + case + "  " + names[case]
            if i in (4, 5):
                frames.append(dict(lines=[label[:23], "pending", "Ready", "j/k move  q quit"], colors=[0]))
            else:
                message = {8: "Cancelled", 9: "Done  81 pass  0 fail  2 open", 10: "Saved results-42.json"}
                header = f"Orbit Lab   {tui.IDS.index(case)+1}/83   " + message.get(i, "Ready")
                frames.append(dict(lines=[header, label] + [""]*11 + ["Graphics need the desktop window"],
                                   colors=[0, 1]))
        normal = dict(before="7"*64, after="7"*64, exit=0, transcript=None, frames=frames)
        crash = dict(normal, exit=71, frames=[dict(frames[0], colors=[])])
        report = dict(language="C++", seed=42, running=False, selection="", cases=rows,
                      parallel=dict(workers=2, logical_cpus=2, peak_tasks=2, batches=32))
        sample = dict(normal=normal, crash=crash, export=report,
                      redirect=("".join(line+"\r\n" for line in lines)).encode().hex())
        self.assertEqual(tui.verify(sample, True)["restored"], 2)
        torn = deepcopy(sample)
        torn["normal"]["frames"][1]["lines"][2] = "> B01  pending"
        self.assertRaisesRegex(ValueError, "Navigation failed at normal frame 1", tui.verify, torn, True)
        for bad in [dict(sample, redirect=""), dict(sample, crash=dict(crash, after="a"*64)),
                    dict(sample, normal=dict(normal, exit=False)), dict(sample, crash=dict(crash, exit=0)),
                    dict(sample, normal=dict(normal, frames=frames[:-1])),
                    dict(sample, export=dict(report, cases=rows[::-1]))]:
            self.assertRaises(ValueError, tui.verify, bad, True)
        for i in range(len(frames)):
            bad = deepcopy(sample)
            bad["normal"]["frames"][i]["colors"] = []
            self.assertRaises(ValueError, tui.verify, bad, True)
        bad = deepcopy(sample)
        bad["normal"]["frames"][1]["lines"][1] = "> B01  Package identity"
        self.assertRaises(ValueError, tui.verify, bad, True)


if __name__ == "__main__":
    unittest.main()
