from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from model import load_limit, motion, timing, update


class ModelTest(unittest.TestCase):
    def test_limit(self):
        self.assertEqual(load_limit(), 999)
        with tempfile.TemporaryDirectory() as folder:
            asset = Path(folder) / "limit.txt"
            with self.assertRaises(FileNotFoundError):
                load_limit(asset)
            for data in (b"", b"0", b"1000", b"7\n\n", b" 7", b"7\r"):
                asset.write_bytes(data)
                with self.assertRaises(ValueError):
                    load_limit(asset)
            asset.write_bytes(b"7\r\n")
            self.assertEqual(update(7, "add", load_limit(asset)), 7)

    def test_tally(self):
        count = 0
        for action, expected in (("undo", 0), ("add", 1), ("add", 2), ("undo", 1), ("reset", 0)):
            count = update(count, action, 999)
            self.assertEqual(count, expected)
        with self.assertRaises(ValueError):
            update(4, "bad", 999)

    def test_motion(self):
        self.assertEqual(motion(0), motion(12 * 10**7))
        self.assertEqual(motion(3)[1:], (1, 0.5, 0))
        self.assertEqual(motion(6)[1:], (0, 1, 0))
        self.assertEqual(motion(1.5)[2:], (0.75, 1))
        self.assertEqual(motion(1.75)[2:], motion(13.75)[2:])

    def test_statistics(self):
        self.assertEqual(timing([10] * 19 + [30]), (1000 / 11, 10, 10))


if __name__ == "__main__":
    unittest.main()
