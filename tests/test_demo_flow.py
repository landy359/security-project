"""Regression tests for the assisted first run and the recovery window."""
import tempfile
import unittest
from unittest.mock import patch

from monitor.engine import Engine, Settings, ActionError
from monitor.memory import REGIONS
from tests.test_guided import PracticeProcess


class Demo(PracticeProcess):
    def __init__(self, target):
        super().__init__(target)
        self.locked = target.controls_locked

    def finish_practice(self):
        self.locked = False
        super().finish_practice()


class FlowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.e = Engine(tmp.name, True, Settings(.1, 1, 0, 2, 2), Demo)
        self.addCleanup(self.e.close)
        self.digest = "original"
        self.e.read_hashes = lambda: {"digests":{"app":self.digest}, "excluded":[], "errors":[]}
        self.e.measure = lambda: dict.fromkeys(REGIONS, 300)

    def act(self, name):
        self.e.action(name, self.e.rev)

    def run_calibration(self, name):
        self.act(name)
        for _ in range(2):
            self.assertTrue(self.e.process.locked)
            self.assertEqual(self.e.process.practice, name == 'guided')
            for _ in range(2):
                self.e.next_rss = 0
                self.e.tick()
            if name == 'calibrate_manual':
                self.act('finish_run')
        self.assertEqual(self.e.phase, 'review')
        self.assertTrue(self.e.process.locked)

    def test_controls_locked_in_all_modes(self):
        for name in ('guided', 'calibrate_manual', 'calibrate'):
            self.run_calibration(name)
            self.act('save')
            self.assertFalse(self.e.process.locked)
            self.act('close')

    def test_changes_prevent_unlock(self):
        self.run_calibration('calibrate_manual')
        self.digest = 'changed'
        with self.assertRaises(ActionError):
            self.act('save_watch')
        self.assertTrue(self.e.process.locked)
        self.assertIsNone(self.e.base)

    def test_demo_window_ends_on_check_or_exit(self):
        self.run_calibration('guided')
        self.act('save_watch')
        self.assertFalse(self.e.process.locked)
        self.digest = 'changed'
        self.act('hash')
        self.assertEqual(self.e.phase,'frozen')
        with patch('monitor.engine.time.monotonic', return_value=100):
            self.act('force_resume')
            self.assertEqual(self.e.snapshot()['restore_seconds'],10)
        with patch('monitor.engine.time.monotonic', return_value=106.2):
            self.assertEqual(self.e.snapshot()['restore_seconds'],4)
            self.act('hash')
            self.assertEqual(self.e.phase, 'frozen')
            self.assertEqual(self.e.snapshot()['restore_seconds'],0)
            self.act('force_resume')
            self.digest = 'original'
            self.act('hash')
            self.assertEqual(self.e.snapshot()['restore_seconds'],0)
            self.assertEqual(self.e.hash['result'],'match')
            self.act('close')
            self.assertIsNone(self.e.snapshot()['next_check'])

    def test_viewer_demo_refreezes_then_recovers(self):
        e = self.e
        e.select("viewer_demo", e.rev)
        self.assertTrue(e.snapshot()["demo"])
        self.run_calibration("guided")
        self.act("save_watch")
        self.assertFalse(e.process.locked)
        self.digest = "changed"
        self.act("hash")
        with self.assertRaises(ActionError):
            self.act("resume")
        with patch("monitor.engine.time.monotonic", return_value=100) as clock:
            self.act("force_resume")
            clock.return_value = 109.9
            e.tick()
            self.assertEqual(e.phase, "watching")
            clock.return_value = 110
            e.tick()
            self.assertEqual(e.phase, "frozen")
            self.assertEqual(e.hash["result"], "mismatch")
            self.act("force_resume")
            self.digest = "original"
            self.act("hash")
            self.assertEqual(e.phase, "watching")
            self.assertEqual(e.hash["result"], "match")
            self.assertEqual(e.snapshot()["restore_seconds"], 0)
        self.act("close")
        for target in ("viewer", "demo"):
            e.select(target, e.rev)
            self.assertIsNone(e.base)
        e.select("viewer_demo", e.rev)
        self.assertIsNotNone(e.base)
