import unittest

from orbit_loopback import validate


class LoopbackTest(unittest.TestCase):
    def test_require_complete_exchange(self):
        for case, peer in (("N01", "127.0.0.1"), ("N05", "::1")):
            row = dict(id=case, status="pass", observed=peer +
                       " peer verified, five binary bytes, ordered OK and echo, incomplete frame rejected, reverse reply after EOF")
            data = dict(schema=1, language="C++", seed=42, selection=case, running=False, cases=[row])
            validate(data, case, 42, 0)
            for change in (dict(seed=0), dict(running=True), dict(selection=""), dict(cases=[]),
                           dict(cases=[row, row]), dict(cases=[dict(row, id="N02")]),
                           dict(cases=[dict(row, status="blocked")]),
                           dict(cases=[dict(row, observed="IPv6 ::1: Half-close socket error 10057")]),
                           dict(cases=[dict(row, observed=row["observed"].split("echo")[0])])):
                with self.subTest(case=case, change=change), self.assertRaises(ValueError):
                    validate(dict(data, **change), case, 42, 0)
            with self.assertRaises(ValueError):
                validate(data, case, 42, 1)
