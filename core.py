"""GrowTogether private profile state and calendar engine (Python stdlib)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import calendar
import hashlib
import importlib
import json
import math
import sqlite3
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class DomainError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


V1_TABLES = ("protocols", "goals", "checkins", "rests", "rewards", "reviews", "outbox")
MENTOR_TABLES = ("mentor_proposals", "mentor_delivery")
TABLES = (*V1_TABLES, "pending_checkins", "checkin_corrections", "enrollments", *MENTOR_TABLES)
MENTOR_ACTIONS = {"mentor_context", "propose", "proposal_status", "owner_pending", "owner_decide",
                  "reminder_reserve", "reminder_validate", "reminder_outcome"}
MENTOR_READ_ONLY = {"mentor_context", "proposal_status", "owner_pending"}
SCHEMA_VERSION = 2
ONE_DAY = timedelta(days=1)
CADENCES = {"daily", "weekly", "milestone"}
TIERS = {"task", "daily", "weekly", "monthly", "milestone"}
PUBLIC = {
    "dashboard", "save_protocol", "create_goal", "update_goal", "goal_state", "rest",
    "checkin", "claim_reward", "review", "save_review", "reminders", "ack_reminder",
    "export", "delete", "enroll_confirmed", "confirm_checkin", "list_pending_checkins",
    "correct_checkin", "checkin_history",
}
READ_ONLY = {"dashboard", "review", "reminders", "export", "list_pending_checkins", "checkin_history"}


def _optional_module(name):
    # Optional during a rolling install. Do not swallow nested import failures.
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as e:
        if e.name != name:
            raise
        return None


def _studio_module():
    return _optional_module("studio")


def _s(v, label, maxlen, *, required=False):
    if not isinstance(v, str):
        raise DomainError(f"{label} 必须是文字")
    v = v.strip()
    if len(v) > maxlen or (required and not v):
        raise DomainError(f"{label} 必填或超过 {maxlen} 字限制" if required else f"{label} 超过 {maxlen} 字限制")
    return v


def _n(v, label, *, low=0, high=1_000_000):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not low <= v <= high or not math.isfinite(v):
        raise DomainError(f"{label} 必须在 {low:g} 至 {high:g} 之间")
    return v


def _reminder_time(v):
    tm = _s(v, "提醒时间", 5)
    if tm and (len(tm) != 5 or tm[2] != ":" or not tm[:2].isascii() or not tm[3:].isascii()
               or not tm[:2].isdigit() or not tm[3:].isdigit()
               or not 0 <= int(tm[:2]) <= 23 or not 0 <= int(tm[3:]) <= 59):
        raise DomainError("提醒时间应为 HH:MM")
    return tm


def _day(v, label="日期"):
    try:
        d = date.fromisoformat(v)
        if d.isoformat() != v or not 1900 <= d.year <= 9998:
            raise ValueError
        return d
    except (TypeError, ValueError):
        raise DomainError(f"{label} 必须是有效的 YYYY-MM-DD") from None


def _period(cadence, d, *, start=None, end=None):
    if cadence == "daily":
        return d, d, d.isoformat()
    if cadence == "weekly":
        first = d - timedelta(days=d.weekday())
        year, week, _ = d.isocalendar()
        return first, first + timedelta(days=6), f"{year}-W{week:02d}"
    if cadence == "monthly":
        first = d.replace(day=1)
        return first, d.replace(day=calendar.monthrange(d.year, d.month)[1]), d.isoformat()[:7]
    return start, end, f"{start.isoformat()}/{end.isoformat()}"


def _days(first, last):
    return (first + timedelta(days=i) for i in range(max(0, (last - first).days + 1)))


def _json(d):
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _fingerprint(d):
    try:
        raw = json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError):
        raise DomainError("请求包含无法保存的参数") from None
    if len(raw) > 100_000:
        raise DomainError("请求参数过长")
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class Core:
    def __init__(self, db_path, clock=None):
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Protect a new profile before SQLite writes its first page. Never replace an existing file.
        try:
            self.path.touch(mode=0o600, exist_ok=False)
        except FileExistsError:
            pass
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        cx = sqlite3.connect(self.path, timeout=10)
        try:
            with cx:
                cx.execute("BEGIN IMMEDIATE")
                schema = cx.execute("PRAGMA user_version").fetchone()[0]
                if schema > SCHEMA_VERSION:
                    raise DomainError("此数据文件来自更新版本，请升级程序。")
                for t in TABLES:
                    cx.execute(f"CREATE TABLE IF NOT EXISTS {t} (key TEXT PRIMARY KEY, body TEXT NOT NULL)")
                if schema < 2:
                    for row in self._all(cx, "checkins"):
                        row.setdefault("version", 1)
                        row.setdefault("voided", False)
                        row.setdefault("original_date", row["date"])
                        row.setdefault("original_quantity", row["quantity"])
                        self._put(cx, "checkins", row["idempotency_key"], row)
                studio = _studio_module()
                if studio:
                    studio.init_schema(cx)
                cx.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        finally:
            cx.close()

    def _handlers(self):
        return {
            "dashboard": self._dashboard, "save_protocol": self._protocol_save,
            "create_goal": self._goal_create, "update_goal": self._goal_update, "goal_state": self._goal_state,
            "rest": self._rest, "checkin": self._checkin, "claim_reward": self._claim,
            "review": self._review, "save_review": self._review_save, "reminders": self._reminders,
            "ack_reminder": self._ack_reminder, "export": self._export, "delete": self._delete,
            "enroll_confirmed": self._enroll_confirmed, "confirm_checkin": self._confirm_checkin,
            "list_pending_checkins": self._list_pending_checkins, "correct_checkin": self._correct_checkin,
            "checkin_history": self._checkin_history,
        }

    def _route(self, action):
        if not isinstance(action, str):
            raise DomainError("未知操作", 404)
        if action in PUBLIC:
            return self._handlers()[action], action in READ_ONLY
        if action in MENTOR_ACTIONS:
            bridge = _optional_module("mentor_bridge")
            if bridge:
                return lambda cx, d: bridge.handle(self, cx, action, d), action in MENTOR_READ_ONLY
        studio = _studio_module()
        if studio is not None and action in studio.ACTIONS:
            return lambda cx, d: studio.handle(self, cx, action, d), action in studio.READ_ONLY
        raise DomainError("未知操作", 404)

    def _apply(self, cx, action, data):
        """Use only within a caller's existing transaction, after its own permission checks."""
        if not isinstance(data, dict):
            raise DomainError("请求参数必须是对象")
        handler, _ = self._route(action)
        return handler(cx, data)

    def call(self, action: str, data: dict | None = None):
        return self._transaction(action, data)

    def call_authorized(self, action: str, data: dict, kind: str):
        # Defense in depth: no broad mutation privilege is granted by one scoped flag.
        kinds = {"checkin": {"checkin"}, "reward": {"reward_begin", "reward_finish",
                                                  "reward_fail", "reward_publish", "reward_collect"}}
        if not isinstance(kind, str) or not isinstance(action, str) or action not in kinds.get(kind, set()):
            raise DomainError("未知的对话授权", 403)
        return self._transaction(action, data, authorization=kind)

    def _transaction(self, action, data, authorization=None):
        handler, readonly = self._route(action)
        data = {} if data is None else data
        if not isinstance(data, dict):
            raise DomainError("请求参数必须是对象")
        cx = sqlite3.connect(self.path, timeout=10)
        try:
            cx.execute("PRAGMA secure_delete=ON")
            # Acquire the writer lock before reading a state mutation to avoid lost updates.
            cx.execute("BEGIN" if readonly and authorization is None else "BEGIN IMMEDIATE")
            if authorization is not None:
                bridge = _optional_module("mentor_bridge")
                if not bridge or not bridge.permission(self._protocol(cx), authorization):
                    raise DomainError("现有协作协议未授权此对话写入。请在本机确认后再操作。", 403)
            out = handler(cx, data)
            cx.commit()
            return out
        except sqlite3.Error as e:
            cx.rollback()
            raise DomainError("本地数据库暂时不可用，请稍后重试。", 503) from e
        except Exception:
            cx.rollback()
            raise
        finally:
            cx.close()

    @staticmethod
    def _get(cx, table, key):
        row = cx.execute(f"SELECT body FROM {table} WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    @staticmethod
    def _all(cx, table):
        return [json.loads(r[0]) for r in cx.execute(f"SELECT body FROM {table} ORDER BY rowid")]

    @staticmethod
    def _put(cx, table, key, value):
        cx.execute(f"INSERT INTO {table}(key,body) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET body=excluded.body",
                   (key, _json(value)))

    def _protocol(self, cx, *, required=False):
        row = cx.execute("SELECT body FROM protocols ORDER BY rowid DESC LIMIT 1").fetchone()
        if required and row is None:
            raise DomainError("请先确认成长协作协议", 409)
        return json.loads(row[0]) if row else None

    def _now(self, p=None):
        now = self.clock()
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        return now.astimezone(ZoneInfo(p["timezone"] if p else "UTC"))

    def _stamp(self, p=None):
        return self._now(p).isoformat(timespec="seconds")

    def _protocol_save(self, cx, d):
        if d.get("confirmed") is not True:
            raise DomainError("成长协作协议必须经用户明确确认")
        old = self._protocol(cx)
        zone = _s(d.get("timezone", "UTC"), "时区", 80, required=True)
        try:
            ZoneInfo(zone)
        except (ValueError, ZoneInfoNotFoundError):
            raise DomainError("找不到该 IANA 时区，例如 Asia/Shanghai、UTC") from None
        intensity = _n(d.get("intensity", 2), "督促等级", low=1, high=5)
        if not isinstance(intensity, int):
            raise DomainError("督促等级须为 1 至 5 的整数")
        tm = _reminder_time(d.get("reminder_time", ""))
        raw_survey = d.get("survey", {})
        if not isinstance(raw_survey, dict) or len(raw_survey) > 30:
            raise DomainError("调查资料必须是最多 30 项的对象")
        survey = {}
        for key, val in raw_survey.items():
            k = _s(key, "调查项目", 80, required=True)
            if isinstance(val, bool):
                survey[k] = val
            elif isinstance(val, list) and len(val) <= 12:
                survey[k] = [_s(x, "调查选项", 100) for x in val]
            else:
                survey[k] = _s(val, "调查答案", 600)
        # Platform scheduling is separate from this setting. No notification is sent by this method.
        provisional = {"timezone": zone}
        p = {
            "version": (old["version"] if old else 0) + 1,
            "mentor_name": _s(d.get("mentor_name", ""), "现有导师名称", 80, required=True),
            "timezone": zone,
            "style": _s(d.get("style", "gentle"), "交流风格", 80, required=True),
            "intensity": intensity,
            "survey": survey,
            "reminder_time": tm,
            "confirmed": True,
            "confirmed_at": self._stamp(provisional),
            "trial_start": old["trial_start"] if old else self._now(provisional).date().isoformat(),
            "trial_days": 7,
        }
        self._put(cx, "protocols", str(p["version"]), p)
        return p

    def _validated_goal(self, d, today):
        start = _day(d.get("start_date", today.isoformat()), "开始时间")
        end = _day(d.get("end_date", (start + timedelta(days=29)).isoformat()), "结束时间")
        if end < start or (end - start).days > 3660:
            raise DomainError("结束时间不可早于开始，单一计划最长十年")
        cadence = d.get("cadence", "daily")
        if not isinstance(cadence, str) or cadence not in CADENCES:
            raise DomainError("任务周期需为每日、每周或里程碑")
        target = _n(d.get("target", 1), "目标值", low=0.000001)
        minimum = _n(d.get("minimum", target), "最低完成标准", low=0.000001, high=target)
        tier = d.get("reward_tier", "task")
        if not isinstance(tier, str) or tier not in TIERS:
            raise DomainError("无效的奖励层级")
        if cadence == "milestone" and tier not in {"task", "milestone"}:
            raise DomainError("里程碑任务只接受单项或里程碑奖励")
        if cadence == "weekly" and tier == "daily":
            raise DomainError("周任务的奖励请选择单项、每周、每月或里程碑")
        default_threshold = 1 if (tier == "weekly" and cadence == "daily" or tier == "monthly") else minimum
        reward_rules = d.get("reward_rules", [])
        if not isinstance(reward_rules, list) or len(reward_rules) > 4:
            raise DomainError("每个目标最多添加四条额外奖励规则")
        seen = {tier} if d.get("reward_title") else set()
        normalized = []
        for rule in reward_rules:
            if not isinstance(rule, dict):
                raise DomainError("奖励规则必须是对象")
            kind = rule.get("tier")
            if not isinstance(kind, str) or kind not in TIERS or kind in seen:
                raise DomainError("每个奖励层级只接受一条有效规则")
            if cadence == "milestone" and kind not in {"task", "milestone"} or cadence == "weekly" and kind == "daily":
                raise DomainError("奖励层级与目标周期不匹配")
            seen.add(kind)
            norm = {"tier": kind, "title": _s(rule.get("title", ""), "奖励名称", 100, required=True),
                    "type": _s(rule.get("type", "story"), "奖励形式", 40, required=True),
                    "threshold": _n(rule.get("threshold"), "奖励阈值", low=0.000001)}
            normalized.append(norm)
        strength = d.get("intensity")
        if strength is not None and (type(strength) is not int or not 1 <= strength <= 5):
            raise DomainError("目标督促等级须为 1 至 5 的整数，或留空继承协议")
        days = d.get("reminder_days")
        if days is not None and (not isinstance(days, list) or len(days) > 7
                                 or any(type(x) is not int or not 0 <= x <= 6 for x in days)):
            raise DomainError("提醒日须为 0（周一）至 6（周日）的列表")
        return {
            "name": _s(d.get("name", ""), "目标名称", 100, required=True),
            "category": _s(d.get("category", "general"), "目标类型", 60),
            "current_level": _s(d.get("current_level", ""), "当前水平", 300),
            "target": target, "unit": _s(d.get("unit", "次"), "单位", 30, required=True),
            "cadence": cadence, "minimum": minimum, "start_date": start.isoformat(), "end_date": end.isoformat(),
            "reward_title": _s(d.get("reward_title", ""), "奖励名称", 100),
            "reward_type": _s(d.get("reward_type", "story"), "奖励形式", 40, required=True),
            "reward_tier": tier,
            "reward_threshold": _n(d.get("reward_threshold", default_threshold), "奖励阈值", low=0.000001),
            "reward_rules": normalized,
            "role_reference": _s(d.get("role_reference", ""), "角色参考描述", 500),
            "verification": _s(d.get("verification", "self_report"), "验证方式", 60),
            "intensity": strength,
            "style": _s(d.get("style", ""), "目标交流风格", 80),
            "reminder_time": None if d.get("reminder_time") is None else _reminder_time(d["reminder_time"]),
            "reminder_days": None if days is None else sorted(set(days)),
        }

    def _goal_create(self, cx, d):
        p = self._protocol(cx, required=True)
        today = self._now(p).date()
        g = self._validated_goal(d, today)
        g.update(id=str(uuid.uuid4()), state="active", created_at=self._stamp(p),
                 version=1, state_history=[], plan_history=[])
        self._put(cx, "goals", g["id"], g)
        return g

    def _goal(self, cx, gid):
        if not isinstance(gid, str) or len(gid) > 80:
            raise DomainError("无效的目标编号")
        g = self._get(cx, "goals", gid)
        if not g:
            raise DomainError("找不到这个目标", 404)
        return g

    def _goal_update(self, cx, d):
        p = self._protocol(cx, required=True)
        g = self._goal(cx, d.get("goal_id"))
        if d.get("confirmed") is not True:
            raise DomainError("修改计划需要用户明确确认")
        if d.get("expected_version", g["version"]) != g["version"]:
            raise DomainError("计划已更新，请先读取当前版本", 409)
        requested = d.get("changes")
        if not isinstance(requested, dict) or not requested:
            raise DomainError("请提供要调整的计划字段")
        today = self._now(p).date()
        old_fields = self._validated_goal(g, today)
        if set(requested) - set(old_fields):
            raise DomainError("变更包含未知的计划字段")
        entries = [c for c in self._all(cx, "checkins") if c["goal_id"] == g["id"]]
        if entries and {"start_date", "cadence", "unit"}.intersection(requested):
            raise DomainError("已有打卡时不可更改计量单位、开始日期或周期；请建立新目标")
        fields = self._validated_goal({**old_fields, **requested}, today)
        if entries and fields["end_date"] < max(c["date"] for c in entries):
            raise DomainError("结束日期不可移到已有打卡之前")
        if fields != old_fields:
            g["plan_history"].append({"version": g["version"], "superseded_at": self._stamp(p), "plan": old_fields})
            g.update(fields, version=g["version"] + 1)
            self._put(cx, "goals", g["id"], g)
        return g

    def _goal_state(self, cx, d):
        p = self._protocol(cx, required=True)
        g = self._goal(cx, d.get("goal_id"))
        state = d.get("state")
        if state not in ("active", "paused", "completed"):
            raise DomainError("无效目标状态")
        if state != g["state"]:
            g["state"] = state
            g["state_history"].append({"date": self._now(p).date().isoformat(), "state": state})
            self._put(cx, "goals", g["id"], g)
        return g

    def _rest(self, cx, d):
        p = self._protocol(cx, required=True)
        key = _day(d.get("date", self._now(p).date().isoformat())).isoformat()
        flag = d.get("resting")
        if not isinstance(flag, bool):
            raise DomainError("必须明确设定或取消休息")
        if flag:
            self._put(cx, "rests", key, {"date": key})
        else:
            cx.execute("DELETE FROM rests WHERE key=?", (key,))
        return {"date": key, "resting": flag}

    @staticmethod
    def _state_on(g, d):
        state = "active"
        day = d.isoformat()
        for switch in g["state_history"]:
            if switch["date"] <= day:
                state = switch["state"]
        return state

    @staticmethod
    def _window(g, cadence, d):
        return _period(cadence, d, start=_day(g["start_date"]), end=_day(g["end_date"]))

    @staticmethod
    def _plan_on(g, day):
        """Plan changes take effect that local day, not on earlier completed periods."""
        key = day.isoformat()
        for revision in g["plan_history"]:
            if key < revision["superseded_at"][:10]:
                return {**g, **revision["plan"], "version": revision["version"]}
        return g

    @staticmethod
    def _sum(rows, g, lo, hi):
        a, b = lo.isoformat(), hi.isoformat()
        return math.fsum(c["quantity"] for c in rows
                         if not c.get("voided") and c["goal_id"] == g["id"] and a <= c["date"] <= b)

    def _progress(self, g, today, rows):
        lo, hi, key = self._window(g, g["cadence"], today)
        value = self._sum(rows, g, lo, hi)
        return {"value": value, "met": value >= g["minimum"], "target": g["target"],
                "minimum": g["minimum"], "period": key,
                "start_date": lo.isoformat(), "end_date": hi.isoformat()}

    def _enroll_confirmed(self, cx, d):
        if d.get("confirmed") is not True:
            raise DomainError("整份协议和目标须经用户明确确认")
        key = _s(d.get("idempotency_key", ""), "初始化防重复编号", 128, required=True)
        protocol, goals = d.get("protocol"), d.get("goals")
        if not isinstance(protocol, dict) or not isinstance(goals, list) or not 1 <= len(goals) <= 20:
            raise DomainError("请提供一份协议，以及 1 至 20 个目标")
        if not all(isinstance(g, dict) for g in goals):
            raise DomainError("每个目标必须是对象")
        source = _fingerprint({"protocol": {**protocol, "confirmed": True}, "goals": goals})
        old = self._get(cx, "enrollments", key)
        if old:
            if old["fingerprint"] != source:
                raise DomainError("此初始化编号已经用于另一份协议或计划", 409)
            # Return the originally enrolled versions, never create new goals on a retry.
            return {"protocol": old["protocol"], "goals": old["goals"], "duplicate": True}
        p = self._protocol_save(cx, {**protocol, "confirmed": True})
        records = [self._goal_create(cx, g) for g in goals]
        self._put(cx, "enrollments", key, {"idempotency_key": key, "fingerprint": source,
                                          "protocol": p, "goals": records})
        return {"protocol": p, "goals": records, "duplicate": False}

    def _record_by_id(self, cx, identifier):
        identifier = _s(identifier, "打卡编号", 100, required=True)
        row = next((c for c in self._all(cx, "checkins") if c["id"] == identifier), None)
        if not row:
            raise DomainError("未找到这条打卡", 404)
        return row

    @staticmethod
    def _checkin_result(row, *, duplicate=False, rewards=None, status=None):
        return {"checkin": row, "duplicate": duplicate, "unlocked": rewards or [],
                "status": status or ("duplicate" if duplicate else "recorded")}

    @staticmethod
    def _checkin_collision_request(old, gid, day, qty):
        if (old["goal_id"], old.get("original_date", old["date"]),
                old.get("original_quantity", old["quantity"])) != (gid, day.isoformat(), qty):
            raise DomainError("此防重复编号已用于另一条打卡", 409)

    def _valid_new_checkin(self, cx, p, g, day):
        if day > self._now(p).date() or not _day(g["start_date"]) <= day <= _day(g["end_date"]):
            raise DomainError("仅能打卡计划日期内且不晚于今天的记录")
        if g["state"] != "active" or self._state_on(g, day) != "active":
            raise DomainError("该目标未在运行，请先恢复或选择有效日期", 409)
        if self._get(cx, "rests", day.isoformat()):
            raise DomainError("该日期已标为休息；如要打卡，请先取消休息", 409)

    def _pending_result(self, cx, pending):
        if pending["status"] == "resolved":
            return self._checkin_result(self._record_by_id(cx, pending["resolved_checkin_id"]), duplicate=True)
        existing = self._record_by_id(cx, pending["existing_checkin_id"])
        return {"checkin": None, "duplicate": False, "unlocked": [], "status": "needs_confirmation",
                "pending_id": pending["id"], "existing_checkin": existing}

    def _list_pending_checkins(self, cx, d):
        # Do not reveal transport request keys in this user-facing list.
        return {"pending": [{k: v for k, v in row.items() if k != "idempotency_key"}
                            for row in self._all(cx, "pending_checkins") if row["status"] == "pending"]}

    def _checkin(self, cx, d):
        p = self._protocol(cx, required=True)
        today = self._now(p).date()
        g = self._goal(cx, d.get("goal_id"))
        key = _s(d.get("idempotency_key", ""), "打卡的防重复编号", 128, required=True)
        day = _day(d.get("date", today.isoformat()))
        quantity = _n(d.get("quantity", 1), "打卡数量", low=0.000001)
        old = self._get(cx, "checkins", key)
        if old:
            self._checkin_collision_request(old, g["id"], day, quantity)
            return self._checkin_result(old, duplicate=True)
        old_pending = self._get(cx, "pending_checkins", key)
        if old_pending:
            self._checkin_collision_request(old_pending, g["id"], day, quantity)
            return self._pending_result(cx, old_pending)
        self._valid_new_checkin(cx, p, g, day)
        identical = next((c for c in reversed(self._all(cx, "checkins"))
                          if not c.get("voided") and (c["goal_id"], c["date"], c["quantity"]) ==
                          (g["id"], day.isoformat(), quantity)), None)
        if identical:
            pending = {"id": str(uuid.uuid4()), "idempotency_key": key, "goal_id": g["id"],
                       "date": day.isoformat(), "quantity": quantity, "status": "pending",
                       "existing_checkin_id": identical["id"], "created_at": self._stamp(p)}
            self._put(cx, "pending_checkins", key, pending)
            return self._pending_result(cx, pending)
        return self._insert_checkin(cx, p, g, day, quantity, key)

    def _insert_checkin(self, cx, p, g, day, quantity, key):
        g = self._plan_on(g, day)
        c = {"id": str(uuid.uuid4()), "idempotency_key": key, "goal_id": g["id"],
             "date": day.isoformat(), "quantity": quantity, "recorded_at": self._stamp(p),
             "original_date": day.isoformat(), "original_quantity": quantity,
             "verification": "self_report", "plan_version": g["version"], "version": 1, "voided": False}
        self._put(cx, "checkins", key, c)
        return self._checkin_result(c, rewards=self._evaluate_rewards(cx, p, g, day))

    def _confirm_checkin(self, cx, d):
        p = self._protocol(cx, required=True)
        if d.get("confirmed") is not True:
            raise DomainError("相同打卡的处理方式须经用户明确确认")
        pending_id = _s(d.get("pending_id", ""), "待确认打卡编号", 100, required=True)
        decision = d.get("decision")
        if decision not in ("separate", "use_existing"):
            raise DomainError("请选择另一次独立练习，或使用已有记录")
        pending = next((x for x in self._all(cx, "pending_checkins") if x["id"] == pending_id), None)
        if not pending:
            raise DomainError("未找到这条待确认打卡", 404)
        if pending["status"] == "resolved":
            if pending["decision"] != decision:
                raise DomainError("这条待确认打卡已按另一决定处理", 409)
            return self._pending_result(cx, pending)
        if decision == "separate":
            g = self._goal(cx, pending["goal_id"])
            day = _day(pending["date"])
            self._valid_new_checkin(cx, p, g, day)
            result = self._insert_checkin(cx, p, g, day, pending["quantity"], pending["idempotency_key"])
        else:
            # A correction may have changed the candidate between review and confirmation.
            c = self._record_by_id(cx, pending["existing_checkin_id"])
            if c.get("voided") or (c["date"], c["quantity"]) != (pending["date"], pending["quantity"]):
                raise DomainError("原匹配记录已更正或作废，请核对历史记录再确认", 409)
            result = self._checkin_result(c, duplicate=True)
        pending.update(status="resolved", decision=decision, resolved_checkin_id=result["checkin"]["id"],
                       resolved_at=self._stamp(p))
        self._put(cx, "pending_checkins", pending["idempotency_key"], pending)
        return {**result, "status": "confirmed", "decision": decision}

    def _checkin_history(self, cx, d):
        c = self._record_by_id(cx, d.get("checkin_id", ""))
        rows = [r for r in self._all(cx, "checkin_corrections") if r["checkin_id"] == c["id"]]
        return {"checkin": c, "history": rows}

    def _correct_checkin(self, cx, d):
        p = self._protocol(cx, required=True)
        if d.get("confirmed") is not True:
            raise DomainError("更正或作废打卡须经用户明确确认")
        c = self._record_by_id(cx, d.get("checkin_id", ""))
        g = self._goal(cx, c["goal_id"])
        version = d.get("expected_version")
        if type(version) is not int or version < 1:
            raise DomainError("必须提供读到的打卡版本号")
        key = _s(d.get("idempotency_key", ""), "更正防重复编号", 128, required=True)
        reason = _s(d.get("reason", ""), "更正原因", 400, required=True)
        is_void = d.get("void", False)
        if type(is_void) is not bool:
            raise DomainError("作废标记必须为布尔值")
        if is_void and ("date" in d or "quantity" in d):
            raise DomainError("作废不能与日期或数量调整同次提交")
        if not is_void and "date" not in d and "quantity" not in d:
            raise DomainError("请指定要更正的日期、数量，或选择作废")
        # Keep the exact request fingerprint distinct from the row's mutable current values.
        submitted = {k: d[k] for k in ("date", "quantity") if k in d}
        fingerprint = _fingerprint({"checkin_id": c["id"], "version": version, "reason": reason,
                                    "void": is_void, **submitted})
        old = self._get(cx, "checkin_corrections", key)
        if old:
            if old["fingerprint"] != fingerprint:
                raise DomainError("此更正编号已用于另一项操作", 409)
            return {"checkin": c, "duplicate": True, "unlocked": [], "revoked_rewards": [],
                    "audit": old}
        if c["version"] != version:
            raise DomainError("打卡已经更新，请读取最新版本后再更正", 409)
        if c["voided"]:
            raise DomainError("这条打卡已经作废", 409)
        day = _day(d.get("date", c["date"]))
        qty = _n(d.get("quantity", c["quantity"]), "打卡数量", low=0.000001)
        if day.isoformat() != c["date"]:
            if day > self._now(p).date() or not _day(g["start_date"]) <= day <= _day(g["end_date"]):
                raise DomainError("更正后的日期应在计划内且不晚于今天")
            if self._get(cx, "rests", day.isoformat()):
                raise DomainError("不能把打卡移到休息日")
        if not is_void and (day.isoformat(), qty) == (c["date"], c["quantity"]):
            raise DomainError("打卡内容没有改变")
        plan = self._plan_on(g, day)
        now = self._stamp(p)
        new = {**c, "date": day.isoformat(), "quantity": qty, "voided": is_void, "version": version + 1,
               "plan_version": plan["version"], "corrected_at": now}
        self._put(cx, "checkins", c["idempotency_key"], new)
        unlocked = [] if is_void else self._evaluate_rewards(cx, p, plan, day)
        audit = {"id": str(uuid.uuid4()), "checkin_id": c["id"], "idempotency_key": key,
                 "kind": "void" if is_void else "correction", "reason": reason, "changed_at": now,
                 "before": {k: c[k] for k in ("date", "quantity", "voided", "version", "plan_version")},
                 "after": {k: new[k] for k in ("date", "quantity", "voided", "version", "plan_version")},
                 "fingerprint": fingerprint, "unlocked_reward_ids": [r["id"] for r in unlocked]}
        self._put(cx, "checkin_corrections", key, audit)
        return {"checkin": new, "duplicate": False, "unlocked": unlocked, "revoked_rewards": [], "audit": audit}

    def _evaluate_rewards(self, cx, p, g, day):
        rules = list(g.get("reward_rules", []))
        if g["reward_title"]:
            rules.insert(0, {"title": g["reward_title"], "type": g["reward_type"],
                             "tier": g["reward_tier"], "threshold": g["reward_threshold"]})
        return [r for rule in rules if (r := self._unlock(cx, p, g, day, rule))]

    def _unlock(self, cx, p, g, day, rule):
        tier = rule["tier"]
        cadence = g["cadence"] if tier == "task" else tier
        lo, hi, period = self._window(g, cadence, day)
        rows = self._all(cx, "checkins")
        # If rewarding a longer calendar window, count met task periods, not raw event count.
        if tier == "weekly" and g["cadence"] == "daily" or tier == "monthly":
            by_period = defaultdict(list)
            for c in rows:
                if not c.get("voided") and c["goal_id"] == g["id"] and lo.isoformat() <= c["date"] <= hi.isoformat():
                    d = _day(c["date"])
                    bucket = self._window(g, g["cadence"], d)[2]
                    by_period[bucket].append(c["quantity"])
            # Weekly-goal monthly totals attribute partial weeks only to that month's entries.
            score = sum(math.fsum(values) >= g["minimum"] for values in by_period.values())
        else:
            score = self._sum(rows, g, lo, hi)
        # A plan edit must never unlock a second reward for the same goal/window.
        key = f"{g['id']}:{tier}:{period}"
        if score < rule["threshold"] or self._get(cx, "rewards", key):
            return None
        r = {"id": key, "goal_id": g["id"], "title": rule["title"], "type": rule["type"],
             "tier": tier, "period": period, "status": "unlocked", "unlocked_at": self._stamp(p),
             "claimed_at": None, "content": None, "asset_ref": None,
             "role_reference": g["role_reference"], "score": score, "threshold": rule["threshold"],
             "plan_version": g["version"]}
        self._put(cx, "rewards", key, r)
        return r

    def _claim(self, cx, d):
        p = self._protocol(cx, required=True)
        key = _s(d.get("reward_id", ""), "奖励编号", 160, required=True)
        r = self._get(cx, "rewards", key)
        if not r:
            raise DomainError("奖励尚未解锁或不存在", 404)
        if r.get("studio"):
            raise DomainError("该奖励已进入奖励工坊，请在工坊继续发布或收藏", 409)
        content = _s(d.get("content", ""), "奖励内容", 12000, required=True)
        asset_ref = _s(d.get("asset_ref") or "", "素材收藏位置", 1000)
        if r["status"] == "claimed":
            if (r["content"], r["asset_ref"]) != (content, asset_ref):
                raise DomainError("奖励已经发放，不会重复覆盖", 409)
            return r
        r.update(status="claimed", claimed_at=self._stamp(p), content=content, asset_ref=asset_ref)
        self._put(cx, "rewards", key, r)
        return r

    def _review(self, cx, data):
        p = self._protocol(cx)
        today = self._now(p).date()
        trial = _day(p["trial_start"]) if p else today
        start = max(trial, today - timedelta(days=6))
        rows = self._all(cx, "checkins")
        rests = {r["date"] for r in self._all(cx, "rests")}
        goals, suggestions = [], []
        for g in self._all(cx, "goals"):
            expected = {}
            a, b = max(start, _day(g["start_date"])), min(today, _day(g["end_date"]))
            for d in _days(a, b):
                if self._state_on(g, d) != "active" or d.isoformat() in rests:
                    continue
                lo, hi, key = self._window(g, g["cadence"], d)
                if not lo <= hi or min(hi, _day(g["end_date"])) > today:
                    continue  # Do not count unfinished periods as failures.
                expected[key] = (lo, hi, self._plan_on(g, min(hi, _day(g["end_date"])))["minimum"])
            met = sum(self._sum(rows, g, lo, hi) >= minimum for lo, hi, minimum in expected.values())
            rate = round(100 * met / len(expected), 1) if expected else None
            goals.append({"goal_id": g["id"], "name": g["name"], "expected": len(expected), "met": met,
                          "rate": rate, "value": self._sum(rows, g, a, b), "unit": g["unit"],
                          "plan_version": g["version"]})
            if rate is None:
                suggestions.append(f"「{g['name']}」还没有可评估的完整周期，暂不调整目标。")
            elif rate < 60:
                suggestions.append(f"「{g['name']}」先核对时间、恢复或提醒方式等阻力，不自动降低目标。")
            else:
                suggestions.append(f"「{g['name']}」可先保留当前计划，复盘提醒与奖励是否仍有帮助。")
        return {"start_date": start.isoformat(), "end_date": today.isoformat(),
                "ready": bool(p and (today - trial).days >= 6),
                "goals": goals, "suggestions": suggestions, "rest_days": sum(start.isoformat() <= x <= today.isoformat() for x in rests)}

    def _review_save(self, cx, d):
        p = self._protocol(cx, required=True)
        notes = _s(d.get("notes", ""), "复盘说明", 4000, required=True)
        changes = d.get("changes", "")
        if isinstance(changes, list) and len(changes) <= 20:
            changes = [_s(x, "计划调整提议", 400) for x in changes]
        else:
            changes = _s(changes, "计划调整提议", 2000)
        existing = self._all(cx, "reviews")
        r = {**self._review(cx, {}), "id": str(uuid.uuid4()), "version": len(existing) + 1,
             "notes": notes, "changes": changes, "created_at": self._stamp(p), "protocol_version": p["version"]}
        self._put(cx, "reviews", r["id"], r)
        return r

    def _reminders(self, cx, data):
        p = self._protocol(cx)
        acknowledged = self._all(cx, "outbox")
        if not p:
            return {"due": [], "acknowledged": acknowledged, "next": None}
        now = self._now(p)
        today = now.date()
        local_day = today.isoformat()
        tm = p["reminder_time"]
        current_time = now.strftime("%H:%M")
        due, dates = [], []
        resting = self._get(cx, "rests", local_day) is not None
        rows = self._all(cx, "checkins")
        goals = self._all(cx, "goals")
        profiles = defaultdict(list)
        delivered_goal_ids = {goal_id for receipt in acknowledged if receipt["type"] == "checkin"
                              and receipt["date"] == local_day for goal_id in receipt.get("goal_ids", [])}
        for g in goals:
            if g["state"] != "active" or g["end_date"] < local_day:
                continue
            goal_time = g.get("reminder_time")
            if goal_time is None:
                goal_time = tm
            weekdays = g.get("reminder_days")
            if not goal_time or weekdays == []:
                continue
            first = max(today, _day(g["start_date"]))
            if first == today and (current_time >= goal_time or resting):
                first += ONE_DAY
            last = min(first + timedelta(days=7), _day(g["end_date"]))
            for prospective in _days(first, last):
                if (weekdays is None or prospective.weekday() in weekdays) and not self._get(cx, "rests", prospective.isoformat()):
                    dates.append((prospective.isoformat(), goal_time))
                    break
            if resting or not g["start_date"] <= local_day <= g["end_date"] or current_time < goal_time:
                continue
            if weekdays is not None and today.weekday() not in weekdays:
                continue
            progress = self._progress(g, today, rows)
            if not progress["met"] and g["id"] not in delivered_goal_ids:
                profiles[goal_time].append({"id": g["id"], "name": g["name"], "progress": progress,
                                            "style": g.get("style") or p["style"],
                                            "intensity": g.get("intensity") or p["intensity"]})
        for bucket_time, bucket in sorted(profiles.items()):
            # Use the first pending goal as a stable discriminator when new goals enter an old slot.
            due.append({"key": f"checkin:{local_day}:{bucket_time}:{bucket[0]['id']}", "type": "checkin",
                        "date": local_day, "goals": bucket, "time": bucket_time})
        if tm and goals:
            dates.append(((today + ONE_DAY if current_time >= tm or resting else today).isoformat(), tm))
            age = (today - _day(p["trial_start"])).days
            if not resting and current_time >= tm and age >= 6:
                # One trial review, then weekly. Key identifies the review period, not the retry day.
                anchor = (_day(p["trial_start"]) + timedelta(days=6 + ((age - 6) // 7) * 7)).isoformat()
                if not any(r["end_date"] >= anchor for r in self._all(cx, "reviews")):
                    due.append({"key": f"review:{anchor}", "type": "review", "date": local_day,
                                "period_date": anchor, "time": tm})
        earliest = min(dates) if dates else None
        return {"due": [m for m in due if not self._get(cx, "outbox", m["key"])],
                "acknowledged": acknowledged,
                "next": {"date": earliest[0], "time": earliest[1], "timezone": p["timezone"]} if earliest else None}

    def _ack_reminder(self, cx, d):
        p = self._protocol(cx, required=True)
        key = _s(d.get("key", ""), "提醒编号", 100, required=True)
        old = self._get(cx, "outbox", key)
        if old:
            return old
        match = next((m for m in self._reminders(cx, {})["due"] if m["key"] == key), None)
        if not match:
            raise DomainError("此提醒未到期或已不适用", 409)
        item = {"key": key, "type": match["type"], "date": match["date"], "acknowledged_at": self._stamp(p)}
        if match["type"] == "checkin":
            item["goal_ids"] = [g["id"] for g in match["goals"]]
        self._put(cx, "outbox", key, item)
        return item

    def _dashboard(self, cx, data):
        p = self._protocol(cx)
        day = self._now(p).date()
        rows = self._all(cx, "checkins")
        goals = [{**g, "progress": self._progress(g, day, rows),
                  "in_window": g["start_date"] <= day.isoformat() <= g["end_date"]}
                 for g in self._all(cx, "goals")]
        return {"date": day.isoformat(), "protocol": p, "goals": goals, "checkins": rows,
                "rewards": self._all(cx, "rewards"), "reviews": self._all(cx, "reviews"),
                "rest_dates": [r["date"] for r in self._all(cx, "rests")],
                "reminders": self._reminders(cx, {}),
                "pending_checkins": self._list_pending_checkins(cx, {})["pending"]}

    def _export(self, cx, data):
        studio = _studio_module()
        bridge = _optional_module("mentor_bridge")
        out = {"schema_version": SCHEMA_VERSION, "exported_at": self._stamp(),
               **{t: self._all(cx, t) for t in TABLES if t not in MENTOR_TABLES},
               **({"reward_assets": studio.export_metadata(cx)} if studio else {})}
        if bridge and hasattr(bridge, "export_metadata"):
            out.update(bridge.export_metadata(self, cx))
        else:
            # Never export internal approval/receipt credentials. Keep only common declared metadata.
            allowed = {"id", "key", "state", "status", "action", "summary", "created_at", "updated_at",
                       "resolved_at", "approved_at", "decided_at", "delivered_at", "type", "date", "outcome",
                       "reserved_at", "finished_at", "expires_at"}
            for table in MENTOR_TABLES:
                out[table] = [{k: v for k, v in row.items() if k in allowed} for row in self._all(cx, table)]
        if cx.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='gt_supervision'").fetchone():
            out["supervision"] = {
                "tasks": [dict(json.loads(spec), id=tid, active=bool(active))
                          for tid, spec, active in cx.execute("SELECT id,spec,active FROM gt_supervision")],
                "assignments": [dict(zip(("task","day","status","evidence","submission","feedback","reward"), r))
                                for r in cx.execute("SELECT task,day,status,evidence,submission,feedback,reward FROM gt_assignments")]
            }
        return out

    def _delete(self, cx, d):
        if d.get("confirm") != "DELETE":
            raise DomainError("清除所有导师数据须输入 DELETE")
        for table in TABLES:
            cx.execute(f"DELETE FROM {table}")
        studio = _studio_module()
        if studio:
            studio.clear(cx)
        for table in ("gt_wake_receipts", "gt_assignments", "gt_supervision"):
            if cx.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                cx.execute(f"DELETE FROM {table}")
        return {"deleted": True}
