import os
import sys
import tempfile
import time
import unittest

from monitor.engine import ActionError, Engine, Settings
from monitor.memory import REGIONS
from tests.test_core import FakeProcess


class PracticeProcess(FakeProcess):
    def __init__(self, target):
        super().__init__(target)
        self.practice = target.practice

    def practice_step(self, now):
        assert self.practice
        return "예제 열기"

    def finish_practice(self):
        self.practice = False


class GuidedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.e = Engine(tmp.name, settings=Settings(.1, 1, 0, 2, 2), process_factory=PracticeProcess)
        self.addCleanup(self.e.close)
        self.e.read_hashes = lambda: {"digests": {"app": "orig"}, "excluded": [], "errors": []}
        self.e.measure = lambda: dict.fromkeys(REGIONS, 120)

    def action(self, name):
        self.e.action(name, self.e.rev)

    def review(self):
        self.action("guided")
        for _ in range(4):
            self.e.next_rss = 0
            self.e.tick()
        self.assertEqual(self.e.phase, "review")
        self.assertEqual(self.e.snapshot()["candidate_samples"], 4)

    def test_no_save_until_approved_and_relaunch(self):
        e = self.e
        with self.assertRaises(ActionError):
            self.action("launch_watch")
        self.review()
        self.assertIsNone(e.store.profile(e.profile))
        self.action("save_watch")
        self.assertFalse(e.process.practice)
        self.assertEqual(e.phase, "watching")
        self.assertEqual(e.hash["result"], "match")
        self.action("close")
        self.action("launch_watch")
        self.assertEqual(e.phase, "starting")
        e.tick()
        self.assertEqual(e.phase, "watching")
        self.assertFalse(e.process.practice)

    def test_cancel_and_changed_code_leave_profile_intact(self):
        self.review()
        self.action("save")
        previous = self.e.store.profile(self.e.profile)
        self.action("guided")
        self.action("close")
        self.review()
        self.e.read_hashes = lambda: {"digests": {"app": "other"}, "excluded": [], "errors": []}
        with self.assertRaises(ActionError):
            self.action("save_watch")
        self.assertEqual(self.e.store.profile(self.e.profile), previous)
        self.assertEqual(self.e.phase, "review")

    def test_no_sample_without_ack(self):
        self.action("guided")
        self.e.process.practice_step = lambda now: None
        self.e.tick()
        self.assertEqual(self.e.snapshot()["calibration"]["count"], 0)

    @unittest.skipUnless(sys.platform == "linux" and os.environ.get("DISPLAY"), "Linux GUI 필요")
    def test_real_practice(self):
        from tests.build_demo import build

        build()
        for target in ("demo", "viewer_demo", "viewer", "minesweeper"):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as data:
                e = Engine(data, True, Settings(.1, 1, .2, 7, 2), initial=target)
                try:
                    e.action("guided", e.rev)
                    actions = set()
                    deadline = time.monotonic() + 20
                    while e.phase == "calibrating" and time.monotonic() < deadline:
                        e.tick()
                        if e.cal and e.cal["activity"]:
                            actions.add(e.cal["activity"])
                        time.sleep(.025)
                    self.assertEqual(e.phase, "review", e.failure)
                    expected = ({"예제 열기", "이미지 확대", "이미지 축소", "원본 보기", "이미지 닫기"}
                                if target in ("viewer", "viewer_demo") else
                                {"깃발 표시", "깃발 해제", "첫 칸 열기", "주변 칸 열기", "다음 칸 열기", "새 게임"})
                    self.assertEqual(actions, expected)
                    self.assertEqual(e.candidate["samples"], 14)
                    e.action("save_watch", e.rev)
                    self.assertEqual(e.hash["result"], "match")
                    self.assertEqual(e.phase, "watching")
                finally:
                    e.close()
