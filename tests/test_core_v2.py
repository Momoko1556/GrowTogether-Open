"""V1 migration and natural check-in contract regressions."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from core import Core, DomainError, V1_TABLES


class V2EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "growth.sqlite3"
        self.now = datetime(2026, 12, 7, 11, tzinfo=timezone.utc)
        self.core = Core(self.db, clock=lambda: self.now)
        self.protocol = {"mentor_name": "既有导师", "timezone": "Asia/Shanghai", "style": "温柔",
                         "intensity": 2, "survey": {}}
        self.goal = {"name": "英语", "target": 20, "minimum": 20, "unit": "分钟", "cadence": "daily",
                     "start_date": "2026-12-06", "reward_title": "二十分钟纪念章",
                     "reward_tier": "daily", "reward_threshold": 20}

    def call(self, action, **data):
        return self.core.call(action, data)

    def setup_goal(self):
        return self.call("enroll_confirmed", confirmed=True, idempotency_key="enroll-1",
                         protocol=self.protocol, goals=[self.goal])["goals"][0]

    def check(self, goal, key, qty=20, day="2026-12-07"):
        return self.call("checkin", goal_id=goal["id"], date=day, quantity=qty, idempotency_key=key)

    def test_enrollment_rolls_back_all_rows_and_dedupes_replay(self):
        args = dict(confirmed=True, idempotency_key="enroll", protocol=self.protocol,
                    goals=[self.goal, {**self.goal, "name": "运动", "target": 3, "minimum": 20}])
        with self.assertRaises(DomainError):
            self.call("enroll_confirmed", **args)
        self.assertIsNone(self.call("dashboard")["protocol"])
        self.assertEqual(self.call("dashboard")["goals"], [])
        args["goals"][1]["minimum"] = 3
        result = self.call("enroll_confirmed", **args)
        self.assertFalse(result["duplicate"])
        self.assertEqual(len(result["goals"]), 2)
        again = self.call("enroll_confirmed", **args)
        self.assertTrue(again["duplicate"])
        self.assertEqual(again["goals"], result["goals"])
        self.assertEqual(self.call("dashboard")["protocol"]["version"], 1)
        args["goals"] = args["goals"][:1]
        with self.assertRaisesRegex(DomainError, "另一份"):
            self.call("enroll_confirmed", **args)

    def test_cross_session_same_payload_waits_without_second_record(self):
        g = self.setup_goal()
        first = self.check(g, "session-a")
        b = self.check(g, "session-b")
        self.assertEqual(b["status"], "needs_confirmation")
        self.assertEqual(b["existing_checkin"]["id"], first["checkin"]["id"])
        self.assertEqual(len(self.call("list_pending_checkins")["pending"]), 1)
        self.assertEqual(len(self.call("dashboard")["pending_checkins"]), 1)
        self.assertEqual(self.call("dashboard")["goals"][0]["progress"]["value"], 20)
        self.core = Core(self.db, clock=lambda: self.now)
        self.assertEqual(self.check(g, "session-b")["pending_id"], b["pending_id"])
        args = dict(pending_id=b["pending_id"], decision="use_existing", confirmed=True)
        merged = self.call("confirm_checkin", **args)
        self.assertTrue(merged["duplicate"])
        self.assertEqual(merged["checkin"]["id"], first["checkin"]["id"])
        self.assertTrue(self.check(g, "session-b")["duplicate"])
        self.assertEqual(self.call("list_pending_checkins")["pending"], [])
        with self.assertRaises(DomainError):
            self.call("confirm_checkin", **{**args, "decision": "separate"})

    def test_distinct_repeat_intent_is_explicit_and_atomic(self):
        g = self.setup_goal()
        with ThreadPoolExecutor(8) as ex:
            results = list(ex.map(lambda i: self.check(g, f"session-{i}"), range(14)))
        self.assertEqual(sum(r["status"] == "recorded" for r in results), 1)
        self.assertEqual(sum(r["status"] == "needs_confirmation" for r in results), 13)
        chosen = next(r["pending_id"] for r in results if "pending_id" in r)
        args = dict(pending_id=chosen, decision="separate", confirmed=True)
        with self.assertRaises(DomainError):
            self.call("confirm_checkin", **{**args, "confirmed": False})
        with ThreadPoolExecutor(6) as ex:
            applied = list(ex.map(lambda _: self.call("confirm_checkin", **args), range(8)))
        self.assertEqual(sum(not r["duplicate"] for r in applied), 1)
        self.assertEqual(self.call("dashboard")["goals"][0]["progress"]["value"], 40)
        self.assertEqual(len(self.call("dashboard")["rewards"]), 1)

    def test_correction_and_void_recalculate_without_revoking(self):
        g = self.setup_goal()
        first = self.check(g, "session-a")
        cid = first["checkin"]["id"]
        reward_id = first["unlocked"][0]["id"]
        self.call("claim_reward", reward_id=reward_id, content="已经发放的纪念")
        args = dict(checkin_id=cid, expected_version=1, confirmed=True,
                    idempotency_key="correction-a", reason="分钟数录入错了", quantity=12)
        fixed = self.call("correct_checkin", **args)
        self.assertEqual(fixed["checkin"]["version"], 2)
        self.assertEqual(fixed["audit"]["before"]["quantity"], 20)
        self.assertEqual(fixed["audit"]["after"]["quantity"], 12)
        self.assertEqual(self.call("dashboard")["goals"][0]["progress"]["value"], 12)
        self.assertTrue(self.check(g, "session-a")["duplicate"])
        self.assertTrue(self.call("correct_checkin", **args)["duplicate"])
        with self.assertRaises(DomainError):
            self.call("correct_checkin", **{**args, "idempotency_key": "stale"})
        moved = self.call("correct_checkin", checkin_id=cid, expected_version=2, idempotency_key="correction-b",
                          confirmed=True, reason="其实是昨天", date="2026-12-06")
        self.assertEqual(moved["checkin"]["date"], "2026-12-06")
        self.assertEqual(self.call("dashboard")["goals"][0]["progress"]["value"], 0)
        void = self.call("correct_checkin", checkin_id=cid, expected_version=3, idempotency_key="correction-c",
                         confirmed=True, reason="这次是演示数据", void=True)
        self.assertTrue(void["checkin"]["voided"])
        self.assertEqual(void["revoked_rewards"], [])
        self.assertEqual(self.call("review")["goals"][0]["value"], 0)
        self.assertEqual(self.call("dashboard")["rewards"][0]["content"], "已经发放的纪念")
        history = self.call("checkin_history", checkin_id=cid)
        self.assertEqual([x["after"]["version"] for x in history["history"]], [2, 3, 4])
        self.assertEqual(len(self.call("export")["checkin_corrections"]), 3)
        self.call("delete", confirm="DELETE")
        self.assertEqual(self.call("export")["checkin_corrections"], [])

    def test_correction_can_newly_unlock_but_never_reissues(self):
        g = self.setup_goal()
        c = self.check(g, "a", qty=5)["checkin"]
        def set_qty(n, version):
            return self.call("correct_checkin", checkin_id=c["id"], expected_version=version,
                             confirmed=True, idempotency_key=f"edit-{version}", reason="校正", quantity=n)
        earned = set_qty(20, 1)
        self.assertEqual(len(earned["unlocked"]), 1)
        self.assertEqual(set_qty(15, 2)["unlocked"], [])
        self.assertEqual(set_qty(22, 3)["unlocked"], [])
        self.assertEqual(len(self.call("dashboard")["rewards"]), 1)

    def test_v1_rows_upgrade_and_are_not_recreated(self):
        g = self.setup_goal()
        c = self.check(g, "original")["checkin"]
        # Construct a file with exactly V1 tables and legacy check-in row shape.
        legacy = Path(self.temp.name) / "v1.sqlite3"
        with sqlite3.connect(self.db) as src, sqlite3.connect(legacy) as dst:
            for t in V1_TABLES:
                dst.execute(f"CREATE TABLE {t} (key TEXT PRIMARY KEY, body TEXT NOT NULL)")
                for key, body in src.execute(f"SELECT key,body FROM {t}"):
                    raw = json.loads(body)
                    if t == "checkins":
                        for k in ("version", "voided", "original_date", "original_quantity"):
                            raw.pop(k)
                    dst.execute(f"INSERT INTO {t} VALUES(?,?)", (key, json.dumps(raw)))
            dst.execute("PRAGMA user_version=1")
        self.core = Core(legacy, clock=lambda: self.now)
        dash = self.call("dashboard")
        self.assertEqual(dash["checkins"][0]["id"], c["id"])
        self.assertEqual(dash["checkins"][0]["version"], 1)
        self.assertFalse(dash["checkins"][0]["voided"])
        self.assertEqual(len(dash["rewards"]), 1)
        self.assertTrue(self.check(g, "original")["duplicate"])
        self.assertEqual(self.check(g, "second")["status"], "needs_confirmation")
        self.assertEqual(self.call("export")["schema_version"], 2)

    def test_permission_flag_is_literal_bool_and_checked_on_each_write(self):
        g = self.setup_goal()
        args = dict(goal_id=g["id"], date="2026-12-07", quantity=10, idempotency_key="host")
        with self.assertRaises(DomainError) as blocked:
            self.core.call_authorized("checkin", args, "checkin")
        self.assertEqual(blocked.exception.status, 403)
        self.call("save_protocol", **{**self.protocol, "confirmed": True,
                                      "survey": {"allow_chat_checkins": "true"}})
        with self.assertRaises(DomainError):
            self.core.call_authorized("checkin", args, "checkin")
        self.call("save_protocol", **{**self.protocol, "confirmed": True,
                                      "survey": {"allow_chat_checkins": True}})
        self.assertEqual(self.core.call_authorized("checkin", args, "checkin")["status"], "recorded")
        self.call("save_protocol", **{**self.protocol, "confirmed": True,
                                      "survey": {"allow_chat_checkins": False}})
        with self.assertRaises(DomainError):
            self.core.call_authorized("checkin", {**args, "idempotency_key": "next"}, "checkin")


if __name__ == "__main__":
    unittest.main()
