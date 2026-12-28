"""Host-independent checks for the interaction fixtures and their failure paths."""
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from orbit import ANDROID, android_interactions
from orbit_interaction import record, Window as LinuxWindow
from orbit_windows_interaction import Window


class InteractionTests(unittest.TestCase):
    def test_checksummed_save_boundaries(self):
        self.assertEqual(record(0).hex(), "020000fcc50d7c")
        self.assertEqual(record(1).hex(), "0200018bc23dea")
        self.assertEqual(record(999).hex(), "0203e7e9862964")


    def test_linux_click_waits_for_rendered_frames_then_releases_once(self):
        window = LinuxWindow.__new__(LinuxWindow)
        window.id = "test"
        window.x = Mock(return_value=window.id)
        frame = Mock()
        frame.getpixel.side_effect = [(64, 74, 115), (51, 61, 97)]
        frame.crop.return_value.tobytes.side_effect = [b"a", b"a", b"b", b"b", b"c"]
        window.frame = Mock(return_value=frame)
        window.input((791, 174))
        ops = [call.args[0] for call in window.x.call_args_list]
        self.assertEqual(ops, ["getwindowfocus", "mousemove", "getwindowfocus", "mousedown", "mouseup"])
        self.assertEqual(frame.crop.return_value.tobytes.call_count, 5)

    def test_linux_click_releases_even_on_render_error(self):
        window = LinuxWindow.__new__(LinuxWindow)
        window.id = "test"
        window.x = Mock(return_value=window.id)
        frame = Mock()
        frame.getpixel.return_value = (64, 74, 115)
        window.frame = Mock(side_effect=[frame, RuntimeError("no image")])
        with self.assertRaisesRegex(RuntimeError, "no image"):
            window.input((791, 174))
        self.assertEqual(window.x.call_args.args[0], "mouseup")

    def test_reject_foreign_windows_before_input(self):
        window = Window.__new__(Window)
        window.window = 123
        with patch.object(window, "owned", return_value=False):
            with self.assertRaisesRegex(ValueError, "closed"):
                window.post(0x100, 0x20, 1)

    def test_escape_closes_on_keydown_without_posting_to_a_destroyed_window(self):
        window = Window.__new__(Window)
        with patch.object(window, "api", create=True) as api, patch.object(window, "post") as post:
            api.MapVirtualKeyW.return_value = 1
            window.key(0x1b)
            post.assert_called_once_with(0x100, 0x1b, 1 | (1 << 16))

    def test_windows_tally_tracks_clamped_client_width(self):
        window = Window.__new__(Window)
        window.window = 123
        for width, centres in [(1120, (791, 906, 1021)), (1024, (695, 810, 925))]:
            def size(handle, rect):
                rect._obj.right, rect._obj.bottom = width, 720
                return True
            with patch.object(window, "api", create=True) as api, patch.object(window, "owned", return_value=True), \
                 patch.object(window, "post") as post, patch("orbit_windows_interaction.time.sleep"):
                api.GetClientRect.side_effect = size
                for index, centre in enumerate(centres):
                    window.click_tally(index)
                    self.assertEqual(post.call_args_list[-2].args, (0x201, 1, centre | (174 << 16)))

    def test_android_needs_two_processes_and_removes_test_package(self):
        for other, marker, screenshot, valid in (
            (202, "passed", True, True), (101, "passed", True, False),
            (202, "failed", True, False), (202, "passed", False, False)):
            with self.subTest(other=other, marker=marker, screenshot=screenshot), TemporaryDirectory() as tmp:
                def run(cmd, **kwargs):
                    if "instrument" not in cmd:
                        return sp.CompletedProcess(cmd, 0)
                    stage = cmd[cmd.index("phase") + 1]
                    pid = 101 if stage == "controls" else other
                    log = (f"INSTRUMENTATION_RESULT: pid={pid}\n"
                           f"INSTRUMENTATION_RESULT: orbit={stage} {marker}\n"
                           "INSTRUMENTATION_CODE: -1\n")
                    return sp.CompletedProcess(cmd, 0, stdout=log.encode())
                png = b"\x89PNG\r\n\x1a\n" + bytes(6000) if screenshot else b""
                with patch("orbit.sp.run", side_effect=run) as call, \
                     patch("orbit.sp.check_output", return_value=png), patch("orbit.orbit_android_tls.run") as tls:
                    if valid:
                        android_interactions(["adb"], Path(tmp))
                        tls.assert_called_once_with(["adb"], Path(tmp))
                        self.assertTrue((Path(tmp) / "reopen.png").is_file())
                    else:
                        with self.assertRaises(ValueError):
                            android_interactions(["adb"], Path(tmp))
                        tls.assert_not_called()
                    self.assertEqual(call.call_args.args[0], ["adb", "uninstall", ANDROID + ".test"])
