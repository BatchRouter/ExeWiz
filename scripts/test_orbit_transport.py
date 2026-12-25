"""Run with python -m unittest discover -s scripts -p test_orbit_transport.py.

Set ORBIT_TRANSPORT_TEST to the compiled orbit_transport_test for native controls.
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import orbit_transport as probes


class TransportControls(unittest.TestCase):
    def test_http_evidence(self):
        row = dict(id="N09", status="pass", observed=probes.HTTP_RESULT)
        probes.check_http([row])
        for bad in ([], [row, row], [dict(row, status="blocked")],
                    [dict(row, observed="Compression needs zlib")]):
            with self.assertRaisesRegex(ValueError, "N09"):
                probes.check_http(bad)
        with patch.object(probes, "drive", return_value="N09 blocked Compression needs zlib"):
            with self.assertRaisesRegex(ValueError, "Incomplete N09"):
                probes.http_controls("unused")

    def test_streaming_evidence(self):
        for windows, channel in ((False, "socket"), (True, "named pipe")):
            detail = ("WebSocket fragments and close, split UTF-8 events, local "
                      + channel + " framing and EOF verified")
            row = dict(id="N10", status="pass", observed=detail)
            probes.check_streaming([row], windows)
            for bad in ([], [row, row], [dict(row, status="blocked")],
                        [dict(row, observed=detail.replace("and EOF ", ""))],
                        [dict(row, observed=probes.streaming_result(not windows))]):
                with self.assertRaisesRegex(ValueError, "N10"):
                    probes.check_streaming(bad, windows)
            with patch.object(probes, "drive", return_value="N10 blocked missing IPC"):
                with self.assertRaisesRegex(ValueError, "Incomplete N10"):
                    probes.streaming_controls("unused", windows)

    def test_reference_certificates(self):
        result = probes.tls_controls()
        if result["status"] == "blocked":
            self.skipTest(result["reason"])
        self.assertEqual(len(result["checks"]), 8)
        for identity in ("orbit.test", "127.0.0.1"):
            cases = [row for row in result["checks"] if row["identity"] == identity]
            self.assertEqual([row["case"] for row in cases], ["intended", "expired", "unknown CA", "mismatch"])
            self.assertEqual([row["requests"] for row in cases], [1, 0, 0, 0])
            self.assertEqual([row["verify_code"] == 0 for row in cases], [True, False, False, False])

    @unittest.skipUnless(os.getenv("ORBIT_TRANSPORT_TEST"), "Set ORBIT_TRANSPORT_TEST to include native peers")
    def test_reject_incorrect_certificate_reason(self):
        client = Path(os.environ["ORBIT_TRANSPORT_TEST"]).resolve(strict=True)
        run_native = subprocess.run

        def misreport(*args, **kwargs):
            result = run_native(*args, **kwargs)
            if result.stdout.strip() == b"expired":
                result.stdout = b"untrusted\n"
            return result

        with patch.object(probes.subprocess, "run", side_effect=misreport):
            with self.assertRaisesRegex(ValueError, "Native TLS ewz.test expired"):
                result = probes.tls_controls(client)
                if result["status"] == "blocked":
                    self.skipTest(result["reason"])

    def test_incomplete_or_inconsistent_results(self):
        rows = [f"{case} blocked unavailable" for case in probes.CASES]
        for output, code in [(rows[:2], 3), (rows + rows, 3), (rows, 0)]:
            proc = subprocess.CompletedProcess([], code, "\n".join(output), "")
            with patch.object(probes.subprocess, "run", return_value=proc), self.assertRaises(ValueError):
                probes.run("not executed")

    def test_no_lookup_or_public_bind(self):
        for udp in (False, True):
            with probes.listener(udp) as server:
                host, port = server.getsockname()
                self.assertEqual(host, "127.0.0.1")
                self.assertGreater(port, 0)
                self.assertEqual(server.family, socket.AF_INET)

    @unittest.skipUnless(os.getenv("ORBIT_TRANSPORT_TEST"), "Set ORBIT_TRANSPORT_TEST to include native peers")
    def test_native_and_malformed_peers(self):
        client = Path(os.environ["ORBIT_TRANSPORT_TEST"]).resolve(strict=True)
        for args in (["N06", "0"], ["N06", "65536"], ["N11", "1x"], ["N07", "1"], ["N09", "1"]):
            result = subprocess.run([client, *args], timeout=5, capture_output=True)
            self.assertEqual(result.returncode, 2)
        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "results.json"
            command = [sys.executable, probes.__file__, client, "--output", output]
            proc = subprocess.run(command, timeout=60, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report, json.loads(proc.stdout))
        native = report["native"]
        self.assertEqual(native["N09"]["status"], "pass")
        http = native["N09"]["checks"]
        self.assertEqual(http["valid"], "N09 pass " + probes.HTTP_RESULT)
        self.assertEqual(http["valid"], http["recovery"])
        self.assertEqual(set(http["rejected"]), {"redirect", "link", "chunk", "range", "retry", "size",
                                                 "checksum", "short", "trailing", "expanded", "content"})
        self.assertEqual(http["rejected"]["trailing"], "N09 fail Invalid compressed body")
        self.assertEqual(native["N07"]["status"], "pass")
        if report["python_tls_reference_only"]["status"] == "pass":
            self.assertEqual(native["N07"]["peer_control"], "pass")
            checks = native["N07"]["checks"]
            self.assertEqual([row["verdict"] for row in checks],
                             ["verified", "expired", "untrusted", "mismatch"] * 2)
            self.assertEqual([row["requests"] for row in checks], [1, 0, 0, 0] * 2)
        else:
            self.assertEqual(native["N07"]["peer_control"], "blocked")
        for case in ("N06", "N08", "N09", "N10", "N11"):
            self.assertEqual(native[case]["peer_control"], "pass")
            self.assertTrue(native[case]["rejected_control"].startswith(case + " fail "))


if __name__ == "__main__":
    unittest.main()
