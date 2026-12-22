"""Mutation checks for the isolated transport evidence reader. No network is needed."""
import unittest
from unittest.mock import patch

import verify_orbit_netns as net


class NetworkEvidence(unittest.TestCase):
    def test_refuse_shared_namespace_before_any_network_command(self):
        with patch.object(net.os, "fstat") as parent, patch.object(net.os, "stat") as current, \
                patch.object(net.os, "readlink", return_value="net:[10]"), \
                patch.object(net.Path, "read_text", return_value="0 1000 1"), \
                patch.object(net.socket, "if_nameindex", return_value=[(1, "lo")]), \
                patch.object(net.sp, "check_output") as run:
            parent.return_value.st_ino = current.return_value.st_ino = 10
            with self.assertRaisesRegex(ValueError, "shared network"):
                net.isolated(None, None, 4)
            run.assert_not_called()

    def test_no_credential_or_request_during_denial(self):
        denied = 'connect(3, {sin_addr=inet_addr("127.0.0.1")}) = -1 ECONNREFUSED'
        net.check_trace(denied, "N11", "denied")
        for changed in [denied.replace("127.0.0.1", "192.0.2.1"), denied.replace("ECONNREFUSED", "OK"),
                        denied + ' sendto(3, "GET /", 5)', denied + " Bearer synthetic"]:
            with self.assertRaises(ValueError):
                net.check_trace(changed, "N11", "denied")

    def test_post_retry_and_cancellation_counts(self):
        prefix = 'inet_addr("127.0.0.1") "first", "second", "recovered",'
        actions = ["POST /counter", "GET /retry", "GET /retry", "GET /cancel", "GET /limit", "GET /limit"]

        def trace(paths):
            return prefix + "".join(f'connect(3) sendto(3, "{path} HTTP/1.1", 1)' for path in paths)

        net.check_trace(trace(actions), "N08", "online")
        for changed in [actions[1:], actions + [actions[0]], actions + [actions[3]], actions[::-1]]:
            with self.assertRaisesRegex(ValueError, "Incorrect retry"):
                net.check_trace(trace(changed), "N08", "online")


if __name__ == "__main__":
    unittest.main()
