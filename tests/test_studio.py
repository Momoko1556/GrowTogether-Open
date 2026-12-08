"""Synthetic new reward lifecycle, exact persisted artifacts, and adverse transitions."""
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import sqlite3
import struct
import tempfile
import unittest
import zlib

from core import Core, DomainError


def fake_png():
    """A real 3×2 RGB image, built from known rows, not just a MIME signature."""
    def chunk(kind, val):
        return struct.pack(">I", len(val)) + kind + val + struct.pack(">I", zlib.crc32(kind + val))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 3, 2, 8, 2, 0, 0, 0)) + chunk(
        b"IDAT", zlib.compress((b"\x00" + b"\x00\x44\xcc" * 3) * 2)) + chunk(b"IEND", b"")


class RewardStudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "test.sqlite3"
        self.now = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
        self.c = Core(self.path, clock=lambda: self.now)
        self.c.call("save_protocol", {"confirmed": True, "mentor_name": "虚构导师", "timezone": "UTC",
            "survey": {"rewards": "虚构双语故事", "privacy": "never shared: private context", "appearance": "not cleared global reference"}})
        goal = self.c.call("create_goal", {
            "name": "虚构读书目标", "cadence": "daily", "target": 20, "minimum": 20, "unit": "分钟",
            "role_reference": "已授权的虚构围巾", "reward_tier": "daily", "reward_title": "虚构书签",
        })
        logged = self.c.call("checkin", {"goal_id": goal["id"], "date": "2026-12-03",
                                         "quantity": 20, "idempotency_key": "studio-case"})
        self.reward_id = logged["unlocked"][0]["id"]

    def begin(self, key="studio-begin"):
        return self.c.call("reward_begin", {"request_id": key, "reward_id": self.reward_id})["studio"]["attempt_id"]

    def call(self, action, **fields):
        return self.c.call(action, {"reward_id": self.reward_id, **fields})

    def submission(self, attempt, img=None, **extra):
        img = fake_png() if img is None else img
        return {"attempt_id": attempt, "format": "image", "asset_base64": base64.b64encode(img).decode(),
                "asset_sha256": hashlib.sha256(img).hexdigest(), **extra}

    def test_context_is_minimal_and_story_survives_reload(self):
        ctx = self.call("reward_context")
        self.assertEqual(ctx["preferences"]["reward_preference"], "虚构双语故事")
        self.assertEqual(ctx["progress"]["score"], 20)
        self.assertEqual(ctx["role_reference"], "已授权的虚构围巾")
        self.assertNotIn("private context", str(ctx))
        self.assertNotIn("global reference", str(ctx))
        attempt = self.begin()
        self.assertEqual(attempt, self.begin())
        authored = "宿主原创：一颗纸星落到书签上。"
        obj = self.call("reward_finish", attempt_id=attempt, format="story", content=authored)
        self.assertEqual(("generated", "unlocked"), (obj["studio"]["state"], obj["status"]))
        self.assertEqual(obj, self.call("reward_finish", attempt_id=attempt, format="story", content=authored))
        with self.assertRaises(DomainError):
            self.call("reward_finish", attempt_id=attempt, format="story", content="想覆盖")
        with self.assertRaises(DomainError):
            self.call("claim_reward", content="V1 bypass")
        with self.assertRaises(DomainError):
            self.call("reward_collect")
        published = self.call("reward_publish", attempt_id=attempt)
        self.assertEqual(("published", "claimed"), (published["studio"]["state"], published["status"]))
        self.assertEqual(published, self.call("reward_publish", attempt_id=attempt))
        collected = self.call("reward_collect")
        self.assertEqual(collected, self.call("reward_collect"))
        self.assertEqual(collected["studio"]["state"], "collected")
        self.c = Core(self.path, clock=lambda: self.now)
        self.assertEqual(self.c.call("dashboard")["rewards"][0]["content"], authored)

    def test_real_png_stored_separately_reread_and_deleted(self):
        attempt = self.begin()
        source = fake_png()
        args = self.submission(attempt, source, format="mixed", content="这不是图片提示词，是文字题记。")
        obj = self.call("reward_finish", **args)
        self.assertEqual(obj["studio"]["asset"]["width"], 3)
        self.assertEqual(obj["studio"]["asset"]["height"], 2)
        self.assertEqual(obj["studio"]["asset"]["media_type"], "image/png")
        self.assertNotIn("asset_base64", str(self.c.call("dashboard")))
        self.assertNotIn("asset_base64", str(self.c.call("export")))
        self.c = Core(self.path, clock=lambda: self.now)
        saved = self.call("reward_asset")
        self.assertEqual(saved["sha256"], args["asset_sha256"])
        self.assertEqual(base64.b64decode(saved["asset_base64"]), source)
        self.assertEqual(obj, self.call("reward_finish", **args))
        self.assertEqual(self.call("reward_publish", attempt_id=attempt)["studio"]["state"], "published")
        self.assertEqual(self.call("reward_collect")["studio"]["state"], "collected")
        self.assertEqual(self.c.call("export")["reward_assets"][0]["sha256"], args["asset_sha256"])
        self.c.call("delete", {"confirm": "DELETE"})
        self.assertEqual([], self.c.call("export")["reward_assets"])
        with self.assertRaises(DomainError):
            self.call("reward_asset")

    def test_fake_signature_bad_sha_and_local_byte_corruption(self):
        attempt = self.begin()
        with self.assertRaises(DomainError):
            self.call("reward_finish", attempt_id=attempt, format="image", content="只是图片提示词")
        with self.assertRaises(DomainError):
            self.call("reward_finish", **self.submission(attempt, b"\x89PNG\r\n\x1a\njust a fake"))
        with self.assertRaises(DomainError):
            self.call("reward_finish", **self.submission(attempt, fake_png()[:-1]))
        with self.assertRaises(DomainError):
            self.call("reward_finish", **self.submission(attempt, asset_sha256="a" * 64))
        self.assertEqual(self.call("reward_context")["studio"]["state"], "generating")
        self.call("reward_finish", **self.submission(attempt))
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE studio_assets SET payload=? WHERE reward_id=?", (b"corrupt", self.reward_id))
        with self.assertRaises(DomainError) as err:
            self.call("reward_asset")
        self.assertEqual(err.exception.status, 503)
        with self.assertRaises(DomainError):
            self.call("reward_publish", attempt_id=attempt)

    def test_timeout_and_failure_retry_preserve_earning(self):
        a = self.begin()
        self.now += timedelta(minutes=31)
        self.assertEqual(self.call("reward_context")["studio"]["reason"], "timed_out")
        with self.assertRaises(DomainError):
            self.call("reward_finish", attempt_id=a, format="story", content="旧尝试")
        b = self.begin("new-try")
        self.assertNotEqual(a, b)
        self.assertEqual(self.call("reward_fail", attempt_id=b, reason="host_unavailable")["studio"]["state"], "failed")
        with self.assertRaises(DomainError):
            self.begin("studio-begin")  # Old request ID cannot restart after a replacement attempt.
        c = self.begin("third-try")
        self.call("reward_finish", attempt_id=c, format="story", content="真正创作内容")
        self.assertEqual(self.call("reward_publish", attempt_id=c)["status"], "claimed")
        self.assertEqual(len(self.c.call("dashboard")["checkins"]), 1)

    def test_concurrent_host_attempts_cannot_overwrite(self):
        def run(i):
            try:
                return self.begin("session-" + str(i))
            except DomainError as e:
                return e.status
        with ThreadPoolExecutor(2) as pool:
            observed = list(pool.map(run, range(2)))
        self.assertEqual(sum(isinstance(x, str) for x in observed), 1)
        self.assertIn(409, observed)


if __name__ == "__main__":
    unittest.main()
