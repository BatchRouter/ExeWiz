"""The terminal verifier consumes local files. It never runs programs from the evidence."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import orbit_terminal as terminal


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


if __name__ == "__main__":
    unittest.main()
