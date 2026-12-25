"""Reject mismatched reports even when the totals happen to agree."""
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import compare_orbit_hosts as hosts


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.rows = dict.fromkeys(hosts.IDS, "pending")
        self.rows["N09"] = "pass"
        self.rows["N10"] = "blocked"

    def test_http_peer_requires_rejections_recovery_and_both_build_digests(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            client = folder / "orbit_transport_test"
            client.write_bytes(b"client")
            ok = "N09 pass " + hosts.orbit_transport.HTTP_RESULT
            rejected = {key: "N09 fail " + why for key, why in hosts.orbit_transport.HTTP_FAILURES.items()}
            record = dict(valid=ok, recovery=ok, rejected=rejected,
                          client_sha256=hosts.digest(client), application_sha256="app")
            path = folder / "http.json"
            path.write_text(json.dumps(record))
            hosts.inspect_http(folder, "linux-x64", "app")
            for key in record:
                bad = deepcopy(record)
                if key == "rejected":
                    del bad[key]["trailing"]
                else:
                    bad[key] = "changed"
                path.write_text(json.dumps(bad))
                with self.assertRaisesRegex(ValueError, "HTTP peer"):
                    hosts.inspect_http(folder, "linux-x64", "app")

    def test_streaming_evidence_is_tied_to_native_client_and_application(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            client = folder / "orbit_transport_test.exe"
            client.write_bytes(b"fixture")
            record = dict(valid="N10 pass WebSocket fragments and close, split UTF-8 events, "
                                "local named pipe framing and EOF verified",
                          invalid="N10 fail Wrong continuation",
                          client_sha256=hosts.digest(client), application_sha256="app")
            path = folder / "streaming.json"
            with patch.object(hosts, "native_target", return_value="windows-arm64"):
                path.write_text(json.dumps(record))
                log = folder / "ipc.log"
                controls = "2: 4 workers, 128 frames, 8 rejected controls and recovery verified\n"
                prefix = "1/1 Test #2: orbit_ipc_test ..................."
                linux = controls + prefix + "\n   Passed    0.02 sec\n100% tests passed, 0 tests failed out of 1\n"
                windows = controls + prefix + "   Passed    0.01 sec\n100% tests passed out of 1\n"
                for bad in (linux.replace(controls, ""), controls + linux, linux.replace("#2", "#1"),
                            windows.replace("orbit_ipc_test", "orbit_test"), windows.replace("Passed", "Skipped"),
                            linux.replace("100%", "0%"), windows.replace("out of 1", "out of 10")):
                    log.write_text(bad)
                    with self.assertRaisesRegex(ValueError, "IPC controls"):
                        hosts.inspect_streaming(folder, "windows-arm64", "app")
                for valid in (linux, windows.replace("\n", "\r\n")):
                    log.write_bytes(valid.encode())
                    hosts.inspect_streaming(folder, "windows-arm64", "app")
                for key in record:
                    path.write_text(json.dumps(dict(record, **{key: "changed"})))
                    with self.assertRaisesRegex(ValueError, "streaming peer"):
                        hosts.inspect_streaming(folder, "windows-arm64", "app")

    def test_compare_case_ids_instead_of_totals(self):
        switched = dict(self.rows, N09="blocked", N10="pass")
        with patch.object(hosts, "verify_archive"), patch.object(hosts, "inspect_side", side_effect=[
                dict(cases=self.rows), dict(cases=switched)]):
            with self.assertRaisesRegex(ValueError, "N09.*N10"):
                hosts.compare(hosts.ROOT, "linux-x64", {}, "pin")

    def test_require_both_pre_build_records_to_match_the_archive(self):
        proof = dict(package_sha256="pin", manifest_sha256="manifest", files=2, bytes=450)
        with TemporaryDirectory() as work, patch.object(hosts, "verify_archive", return_value=proof), \
                patch.object(hosts, "inspect_side", side_effect=lambda *args: dict(cases=self.rows)):
            root = Path(work)
            for name in ("direct", "packaged"):
                (root / name).mkdir()
                (root / name / "preflight.json").write_text(json.dumps(proof))
            for name in ("direct", "packaged"):
                record = root / name / "preflight.json"
                for field in proof:
                    record.write_text(json.dumps(dict(proof, **{field: "changed"})))
                    with self.subTest(name=name, field=field), self.assertRaisesRegex(ValueError, "identity"):
                        hosts.compare(root, "linux-x64", {}, "pin", preflight=True)
                record.write_text(json.dumps(proof))
            sides = hosts.compare(root, "linux-x64", {}, "pin", preflight=True)
            self.assertEqual(sides["packaged"]["preflight"], proof)

    def test_show_missing_checks_and_separate_host_counts(self):
        other = dict(self.rows, N09="blocked")
        report = hosts.summarize({"linux-x64": {"direct": {"cases": self.rows}},
                                  "android": {"direct": {"cases": other}}}, "reviewed")
        self.assertIn("| linux-x64 | 1 | 1 | 81 | 0 | 0 |", report)
        self.assertIn("| Android emulator | 0 | 2 | 81 | 0 | 0 |", report)
        self.assertIn("| N09 | pass | blocked |", report)
        for case in hosts.IDS:
            self.assertEqual(report.count("| " + case + " |"), 1)

    def test_interaction_requires_matching_native_binary_and_complete_trace(self):
        result = dict(status="pass", binary_sha256="actual", physical_input=False, steps=[])
        with patch.object(hosts, "read", return_value=result):
            with self.assertRaisesRegex(ValueError, "Wrong interaction build"):
                hosts.inspect_input(hosts.ROOT, "linux-x64", "direct", "other")
            for host, message in (("windows-x64", "Missing Windows"), ("linux-arm64", "Incomplete Linux")):
                with self.assertRaisesRegex(ValueError, message):
                    hosts.inspect_input(hosts.ROOT, host, "packaged", "actual")

    def test_require_exact_tls_reason_request_count_and_executables(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            peer = folder / "orbit_transport_test"
            peer.write_bytes(b"fixture")
            data = dict(status="pass", application_sha256="app", backend="reference",
                        client=dict(name=peer.name, target="linux-x64", sha256=hosts.digest(peer)),
                        checks=[], native_checks=[])
            for host, wrong, mismatch in (("ewz.test", "wrong.test", 62), ("127.0.0.1", "127.0.0.2", 64)):
                for label, code, verdict in (("intended", 0, "verified"), ("expired", 10, "expired"),
                                             ("unknown CA", 20, "untrusted"), ("mismatch", mismatch, "mismatch")):
                    data["checks"].append(dict(case=label, identity=host, verify_code=code, requests=int(not code)))
                    data["native_checks"].append(dict(case=label, identity=wrong if code == mismatch else host,
                                                      verdict=verdict, requests=int(not code), exit=int(bool(code))))
            def verify(record):
                with patch.object(hosts, "read", return_value=record), patch.object(hosts, "native_target", return_value="linux-x64"):
                    return hosts.inspect_tls(folder, "linux-x64", "app")
            self.assertEqual(verify(data)["rejected"], 6)
            for key, index, field, value in (("native_checks", 2, "requests", 1),
                                             ("native_checks", 0, "requests", True),
                                             ("native_checks", 5, "verdict", "untrusted"),
                                             ("native_checks", 3, "identity", "ewz.test"),
                                             ("checks", 7, "verify_code", 62)):
                invalid = deepcopy(data)
                invalid[key][index][field] = value
                with self.assertRaises(ValueError):
                    verify(invalid)
            for invalid in (dict(data, status="blocked"), dict(data, application_sha256="other"),
                            dict(data, native_checks=data["native_checks"][:-1])):
                with self.assertRaises(ValueError):
                    verify(invalid)
            peer.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify(data)
