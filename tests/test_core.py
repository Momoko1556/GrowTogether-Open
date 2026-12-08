"""Deterministic SQLite, calendaring and domain acceptance tests."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core import Core, DomainError


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "test.sqlite3"
        self.now = datetime(2026, 12, 7, 11, 0, tzinfo=timezone.utc)
        self.core = Core(self.db, clock=lambda: self.now)

    def call(self, action, **data):
        return self.core.call(action, data)

    def protocol(self, **overrides):
        args = {"mentor_name": "现有导师", "confirmed": True, "timezone": "Asia/Shanghai",
                "intensity": 3, "style": "幽默", "reminder_time": "18:30",
                "survey": {"督促项目": ["英语", "运动"], "隐私": "只保存相关目标"}}
        return self.call("save_protocol", **{**args, **overrides})

    def goal(self, **overrides):
        args = {"name": "英语", "target": 20, "minimum": 20, "unit": "分钟", "cadence": "daily",
                "reward_title": "双语剧情", "reward_type": "story",
                "role_reference": "灰眼睛，黑发，语气幽默",
                "reward_tier": "daily", "reward_threshold": 20}
        return self.call("create_goal", **{**args, **overrides})

    def check(self, g, n, key, **extra):
        return self.call("checkin", goal_id=g["id"], quantity=n, idempotency_key=key, **extra)

    def test_protocol_versions_timezone_and_validation(self):
        with self.assertRaises(DomainError):
            self.goal()
        with self.assertRaises(DomainError):
            self.protocol(confirmed=False)
        for bad in ({"timezone": "Mars/Fiction"}, {"intensity": 6}, {"reminder_time": "9:00"}):
            with self.assertRaises(DomainError):
                self.protocol(**bad)
        p = self.protocol()
        self.now += timedelta(hours=8)
        q = self.protocol(style="温柔", intensity=5)
        self.assertEqual((p["version"], q["version"], q["trial_start"]), (1, 2, "2026-12-07"))
        self.assertEqual(self.call("dashboard")["date"], "2026-12-08")
        self.assertEqual(self.call("dashboard")["protocol"]["style"], "温柔")
        self.assertEqual(len(self.call("export")["protocols"]), 2)

    def test_independent_goals_restart_reward_and_durable_idempotency(self):
        self.protocol()
        a = self.goal()
        b = self.goal(name="运动", target=3, minimum=3, unit="次", cadence="weekly",
                      reward_title="运动奖励", reward_type="illustration", reward_tier="weekly", reward_threshold=3)
        self.assertEqual(self.check(a, 12, "A1")["unlocked"], [])
        r, = self.check(a, 8, "A2")["unlocked"]
        self.assertEqual((r["tier"], r["score"], r["role_reference"]), ("daily", 20, "灰眼睛，黑发，语气幽默"))
        self.assertEqual(self.check(b, 1, "B1")["unlocked"], [])
        self.core = Core(self.db, clock=lambda: self.now)
        self.assertTrue(self.check(a, 8, "A2")["duplicate"])
        with self.assertRaises(DomainError):
            self.check(a, 9, "A2")
        with self.assertRaises(DomainError):
            self.check(b, 8, "A2")
        self.assertEqual(self.check(a, 4, "A3")["unlocked"], [])
        view = self.call("dashboard")
        self.assertEqual([x["progress"]["value"] for x in view["goals"]], [24, 1])
        self.assertEqual(len(view["rewards"]), 1)
        claimed = self.call("claim_reward", reward_id=r["id"], content="今天的双语故事：The quiet library.")
        self.assertEqual(claimed["status"], "claimed")
        self.assertEqual(self.call("claim_reward", reward_id=r["id"], content=claimed["content"]), claimed)
        with self.assertRaises(DomainError):
            self.call("claim_reward", reward_id=r["id"], content="重复发放")
        with self.assertRaises(DomainError):
            self.call("claim_reward", reward_id="locked", content="未解锁")

    def test_reward_levels_distinct_and_monthly_counts_completion(self):
        self.protocol()
        a = self.goal(reward_rules=[
            {"tier": "task", "title": "单项", "threshold": 20},
            {"tier": "weekly", "title": "双语周末", "threshold": 2},
            {"tier": "monthly", "title": "十二月收藏", "threshold": 2}])
        self.assertEqual({r["tier"] for r in self.check(a, 50, "A1")["unlocked"]}, {"daily", "task"})
        self.now += timedelta(days=1)
        rewards = self.check(a, 20, "A2")["unlocked"]
        self.assertEqual({r["tier"] for r in rewards}, {"daily", "weekly", "monthly", "task"})
        self.assertEqual(next(r for r in rewards if r["tier"] == "monthly")["period"], "2026-12")
        self.assertEqual(self.check(a, 2, "A3")["unlocked"], [])

    def test_milestone_pause_rest_and_review(self):
        self.protocol()
        a = self.goal()
        m = self.goal(name="小作品", cadence="milestone", target=1, minimum=1, unit="项",
                      reward_tier="milestone", reward_threshold=1)
        self.check(a, 20, "first")
        self.now += timedelta(days=1)
        self.call("rest", resting=True)
        with self.assertRaises(DomainError):
            self.check(a, 20, "rest")
        self.now += timedelta(days=1)
        self.call("goal_state", goal_id=a["id"], state="paused")
        with self.assertRaises(DomainError):
            self.check(a, 20, "paused")
        self.now += timedelta(days=1)
        self.call("goal_state", goal_id=a["id"], state="active")
        self.check(a, 20, "resumed")
        self.assertEqual(self.check(m, 1, "milestone")["unlocked"][0]["tier"], "milestone")
        self.now += timedelta(days=3)
        review = self.call("review")
        self.assertTrue(review["ready"])
        self.assertEqual(review["rest_days"], 1)
        self.assertEqual([(r["expected"], r["met"]) for r in review["goals"]], [(5, 2), (0, 0)])
        saved = self.call("save_review", notes="复盘：先保留目标", changes=["调整提醒时间"])
        self.assertEqual(saved["version"], 1)
        self.assertEqual(self.call("dashboard")["protocol"]["reminder_time"], "18:30")

    def test_reminders_due_and_ack_not_delivery(self):
        self.protocol()
        a = self.goal()
        self.now -= timedelta(hours=1)
        self.assertFalse(self.call("reminders")["due"])
        self.now += timedelta(hours=1)
        before = self.call("reminders")
        key = before["due"][0]["key"]
        self.assertEqual(before["due"][0]["goals"][0]["id"], a["id"])
        self.assertEqual(self.call("reminders")["due"], before["due"])
        ack = self.call("ack_reminder", key=key)
        self.assertEqual(self.call("ack_reminder", key=key), ack)
        self.assertFalse(self.call("reminders")["due"])
        self.now += timedelta(days=6)
        self.assertEqual({m["type"] for m in self.call("reminders")["due"]}, {"checkin", "review"})
        self.call("rest", resting=True)
        self.assertFalse(self.call("reminders")["due"])

    def test_per_goal_reminders_do_not_repeat_after_schedule_edit(self):
        self.protocol(reminder_time="")
        a = self.goal(reminder_time="18:30", reminder_days=[0], style="理性", intensity=4)
        b = self.goal(name="晚读", reminder_time="20:00")
        due, = self.call("reminders")["due"]
        self.assertEqual((due["goals"][0]["style"], due["goals"][0]["intensity"]), ("理性", 4))
        self.call("ack_reminder", key=due["key"])
        self.call("update_goal", goal_id=a["id"], confirmed=True, changes={"reminder_time": "20:00"})
        self.now += timedelta(hours=1)
        due, = self.call("reminders")["due"]
        self.assertEqual([g["id"] for g in due["goals"]], [b["id"]])
        self.call("ack_reminder", key=due["key"])
        c = self.goal(name="第三项", reminder_time="20:00")
        due, = self.call("reminders")["due"]
        self.assertEqual([g["id"] for g in due["goals"]], [c["id"]])

    def test_plan_update_does_not_rewrite_completed_day(self):
        self.protocol()
        a = self.goal()
        self.check(a, 10, "first")
        self.now += timedelta(days=1)
        self.call("update_goal", goal_id=a["id"], confirmed=True,
                  changes={"minimum": 12, "reward_threshold": 12})
        self.assertEqual(self.check(a, 3, "historical", date="2026-12-07")["unlocked"], [])
        self.assertEqual(self.call("review")["goals"][0]["met"], 0)
        self.assertEqual(len(self.check(a, 12, "today")["unlocked"]), 1)

    def test_goal_edit_requires_confirmation_preserves_versions(self):
        self.protocol()
        a = self.goal()
        self.check(a, 4, "one")
        with self.assertRaises(DomainError):
            self.call("update_goal", goal_id=a["id"], changes={"target": 30})
        b = self.call("update_goal", goal_id=a["id"], confirmed=True, expected_version=1, changes={"target": 25})
        self.assertEqual((b["target"], b["version"], b["plan_history"][0]["plan"]["target"]), (25, 2, 20))
        with self.assertRaises(DomainError):
            self.call("update_goal", goal_id=a["id"], confirmed=True, expected_version=1, changes={"target": 30})
        with self.assertRaises(DomainError):
            self.call("update_goal", goal_id=a["id"], confirmed=True, changes={"unit": "次"})

    def test_concurrent_duplicate_does_not_inflate_value_or_reward(self):
        self.protocol()
        a = self.goal()
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(lambda _: self.check(a, 20, "same-key"), range(12)))
        self.assertEqual(sum(not x["duplicate"] for x in results), 1)
        self.assertEqual(sum(len(x["unlocked"]) for x in results), 1)
        self.assertEqual(self.call("dashboard")["goals"][0]["progress"]["value"], 20)

    def test_privacy_export_delete_profile_isolation(self):
        self.protocol()
        a = self.goal()
        self.check(a, 20, "A")
        export = self.call("export")
        self.assertEqual(export["schema_version"], 2)
        self.assertEqual(len(export["goals"]), 1)
        self.assertEqual(len(export["checkins"]), 1)
        other = Core(Path(self.tmp.name) / "other.db", clock=lambda: self.now)
        self.assertIsNone(other.call("dashboard")["protocol"])
        with self.assertRaises(DomainError):
            self.call("delete", confirm=True)
        self.assertTrue(self.call("delete", confirm="DELETE")["deleted"])
        self.core = Core(self.db, clock=lambda: self.now)
        self.assertIsNone(self.call("dashboard")["protocol"])
        self.assertEqual(self.call("dashboard")["rewards"], [])

    def test_bad_input_never_changes_state(self):
        self.protocol()
        a = self.goal()
        for v in (-2, 0, True, float("nan"), float("inf"), "4"):
            with self.assertRaises(DomainError):
                self.check(a, v, "reject")
        for v in ("tomorrow", "2026-12-08", "2026-13-01"):
            with self.assertRaises(DomainError):
                self.check(a, 20, "reject", date=v)
        self.assertEqual(self.call("dashboard")["checkins"], [])


if __name__ == "__main__":
    unittest.main()
