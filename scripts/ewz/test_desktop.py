"""Check the launch contract without reaching the developer's desktop."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import desktop


class WindowChecks(unittest.TestCase):
    def exercise(self, observations):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            installed = root / "apps" / "test.ewiz"
            env = {"EXEWIZ_HOME": str(root)}
            with patch.object(desktop, "observe", side_effect=observations) as probe, \
                    patch.object(subprocess, "run") as run:
                result = desktop.launch_twice("ewiz", installed, root, env)
                self.assertEqual(run.call_count, 2)
                for call in run.call_args_list:
                    self.assertEqual(call.args[0], ["ewiz", "run", installed])
                    self.assertIs(call.kwargs["env"], env)
                    self.assertTrue(call.kwargs["check"])
                self.assertEqual([call.args[0] for call in probe.call_args_list],
                                 [(root / "runtime").resolve()] * 2)
                return result

    def test_requires_two_visible_launches(self):
        rows = self.exercise([["app", 640, 480], ["app", 720, 600]])
        self.assertEqual([row["launch"] for row in rows], ["first", "repeat"])
        self.assertEqual([row["width"] for row in rows], [640, 720])

    def test_wrong_window_and_failed_reopen_do_not_count(self):
        for second in [["app", 20, 100], ["other", 640, 480], ["/bin/app", 640, 480],
                       RuntimeError("no second window")]:
            with self.subTest(second=second), self.assertRaises(RuntimeError):
                self.exercise([["app", 640, 480], second])


class ProfileCleanup(unittest.TestCase):
    def test_share_violation_is_retried_but_never_ignored(self):
        import check_install
        error = PermissionError("locked")
        error.winerror = 32
        with patch.object(check_install.shutil, "rmtree", side_effect=[error, None]) as remove, \
                patch.object(check_install.time, "sleep") as sleep:
            check_install.cleanup(Path("profile"))
            self.assertEqual(remove.call_count, 2)
            sleep.assert_called_once_with(0.25)
        with patch.object(check_install.shutil, "rmtree", side_effect=error), \
                patch.object(check_install.time, "sleep") as sleep:
            with self.assertRaises(PermissionError):
                check_install.cleanup(Path("profile"))
            self.assertEqual(sleep.call_count, 20)

    def test_unrelated_errors_propagate(self):
        import check_install
        with patch.object(check_install.shutil, "rmtree", side_effect=OSError("other")), \
                patch.object(check_install.time, "sleep") as sleep:
            with self.assertRaises(OSError):
                check_install.cleanup(Path("profile"))
            sleep.assert_not_called()
