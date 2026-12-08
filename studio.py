"""Host-authored rewards. Nothing here generates content or downloads assets."""
from __future__ import annotations

import base64
import binascii
from datetime import datetime, timedelta
import hashlib
import re
import struct
import uuid
import zlib

from core import DomainError

ACTIONS = frozenset({
    "reward_context", "reward_begin", "reward_finish", "reward_fail",
    "reward_publish", "reward_collect", "reward_asset",
})
READ_ONLY = frozenset({"reward_context", "reward_asset"})
MAX_ASSET_BYTES = 1_048_576
MAX_PROFILE_ASSET_BYTES = 64 * MAX_ASSET_BYTES
MAX_PIXELS = 16_777_216
MAX_INFLATED_PNG_BYTES = 72 * MAX_ASSET_BYTES
ATTEMPT_WINDOW = timedelta(minutes=30)
FORMATS = {"story", "image", "mixed"}
FAILURES = {"generation_failed", "host_unavailable", "asset_invalid", "cancelled", "timed_out", "other"}


def init_schema(cx):
    cx.execute("""CREATE TABLE IF NOT EXISTS studio_assets (
        reward_id TEXT PRIMARY KEY, media_type TEXT NOT NULL,
        sha256 TEXT NOT NULL, byte_size INTEGER NOT NULL,
        width INTEGER NOT NULL, height INTEGER NOT NULL, payload BLOB NOT NULL
    )""")
    cx.execute("""CREATE TABLE IF NOT EXISTS studio_requests (
        request_id TEXT PRIMARY KEY, reward_id TEXT NOT NULL, attempt_id TEXT NOT NULL
    )""")


def clear(cx):
    cx.execute("DELETE FROM studio_assets")
    cx.execute("DELETE FROM studio_requests")


def export_metadata(cx):
    return [dict(zip(("reward_id", "media_type", "sha256", "byte_size", "width", "height"), row))
            for row in cx.execute("""SELECT reward_id,media_type,sha256,byte_size,width,height
                                     FROM studio_assets ORDER BY reward_id""")]


def _value(value, label, limit, *, required=True):
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise DomainError(f"{label}格式无效或过长")
    return value.strip()


def _size(width, height):
    if not (0 < width <= 8192 and 0 < height <= 8192 and width * height <= MAX_PIXELS):
        raise ValueError("invalid dimensions")
    return width, height


def _png(data):
    if len(data) < 45 or data[8:16] != b"\x00\x00\x00\x0dIHDR":
        raise ValueError("PNG header")
    w, h, depth, color, comp, filt, interlace = struct.unpack_from(">IIBBBBB", data, 16)
    _size(w, h)
    allowed = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
    if depth not in allowed.get(color, ()) or comp or filt or interlace not in (0, 1):
        raise ValueError("PNG flags")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    passes = ((0, 0, 1, 1),) if not interlace else (
        (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
        (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
    spans = []
    for x, y, dx, dy in passes:
        if x < w and y < h:
            px, py = (w - x + dx - 1) // dx, (h - y + dy - 1) // dy
            spans.append((1 + ((px * channels * depth + 7) // 8), py))
    expected = sum(stride * rows for stride, rows in spans)
    if expected > MAX_INFLATED_PNG_BYTES:
        raise ValueError("PNG decoded size")
    chunks, off, ended, palette, idat_closed = [], 8, False, False, False
    while off + 12 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, off)
        end = off + 8 + length
        if end + 4 > len(data):
            raise ValueError("PNG chunk length")
        value = data[off + 8:end]
        if zlib.crc32(data[off + 4:end]) != struct.unpack_from(">I", data, end)[0]:
            raise ValueError("PNG checksum")
        if kind == b"IDAT":
            if idat_closed or (color == 3 and not palette):
                raise ValueError("PNG chunk order")
            chunks.append(value)
        elif kind == b"IEND":
            ended = length == 0 and end + 4 == len(data)
            break
        else:
            if chunks:
                idat_closed = True
            if kind == b"PLTE":
                if chunks or palette or not length or length % 3 or length > 768:
                    raise ValueError("PNG palette")
                palette = True
            elif kind == b"IHDR" and off != 8:
                raise ValueError("duplicate PNG header")
            elif kind != b"IHDR" and not (kind[0] & 32):
                raise ValueError("unknown critical PNG chunk")
        off = end + 4
    if not ended or not chunks:
        raise ValueError("missing PNG image")
    dec = zlib.decompressobj()
    pixels = dec.decompress(b"".join(chunks), expected + 1)
    if len(pixels) != expected or not dec.eof or dec.unused_data or dec.unconsumed_tail:
        raise ValueError("PNG compressed data")
    offset = 0
    for stride, rows in spans:
        if any(x > 4 for x in pixels[offset:offset + stride * rows:stride]):
            raise ValueError("PNG row filter")
        offset += stride * rows
    return w, h


def _jpeg(data):
    if not data.endswith(b"\xff\xd9"):
        raise ValueError("JPEG end")
    i, dims, saw_scan = 2, None, False
    while i < len(data) - 1:
        if data[i] != 0xff:
            raise ValueError("JPEG marker")
        while i < len(data) and data[i] == 0xff:
            i += 1
        if i >= len(data):
            raise ValueError("JPEG marker")
        tag = data[i]
        i += 1
        if tag == 0xd9:
            break
        if tag in (0, 0xd8) or 0xd0 <= tag <= 0xd7 or i + 2 > len(data):
            raise ValueError("JPEG segment")
        length = struct.unpack_from(">H", data, i)[0]
        if length < 2 or i + length > len(data):
            raise ValueError("JPEG length")
        if tag in (0xc0, 0xc1, 0xc2):
            if length < 11 or dims is not None:
                raise ValueError("JPEG frame")
            h, w = struct.unpack_from(">HH", data, i + 3)
            dims = _size(w, h)
        i += length
        if tag == 0xda:
            if dims is None:
                raise ValueError("JPEG missing frame")
            start = i
            while i < len(data) - 1:
                if data[i] != 0xff:
                    i += 1
                    continue
                trial = i + 1
                while trial < len(data) and data[trial] == 0xff:
                    trial += 1
                if trial == len(data):
                    raise ValueError("JPEG truncated")
                marker = data[trial]
                if marker == 0 or 0xd0 <= marker <= 0xd7:
                    i = trial + 1
                else:
                    break
            saw_scan = saw_scan or i > start
            if i >= len(data) - 1:
                raise ValueError("JPEG entropy segment")
    if not saw_scan or not dims or i != len(data):
        raise ValueError("missing JPEG scan")
    return dims


def _webp(data):
    if len(data) < 26 or data[8:12] != b"WEBP" or int.from_bytes(data[4:8], "little") + 8 != len(data):
        raise ValueError("WebP container")
    off, canvas, image = 12, None, None
    while off + 8 <= len(data):
        kind, length = data[off:off + 4], int.from_bytes(data[off + 4:off + 8], "little")
        end = off + 8 + length
        if end > len(data):
            raise ValueError("WebP chunk")
        val = data[off + 8:end]
        if kind == b"VP8X":
            if off != 12 or length != 10 or val[0] & 0x02:
                raise ValueError("animated WebP is unsupported")
            canvas = _size(1 + int.from_bytes(val[4:7], "little"), 1 + int.from_bytes(val[7:10], "little"))
        elif kind in (b"VP8 ", b"VP8L"):
            if image is not None:
                raise ValueError("duplicate WebP image")
            if kind == b"VP8 ":
                if length <= 10 or val[0] & 1 or val[3:6] != b"\x9d\x01\x2a":
                    raise ValueError("WebP VP8 data")
                w, h = struct.unpack_from("<HH", val, 6)
                image = _size(w & 0x3fff, h & 0x3fff)
            else:
                if length <= 5 or val[0] != 0x2f or val[4] & 0xe0:
                    raise ValueError("WebP VP8L data")
                bits = int.from_bytes(val[1:5], "little")
                image = _size((bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1)
        off = end + length % 2
    if off != len(data) or image is None or (canvas is not None and canvas != image):
        raise ValueError("malformed WebP")
    return image


def _decode(raw, supplied):
    if not isinstance(raw, str) or not (1 <= len(raw) <= 4 * ((MAX_ASSET_BYTES + 2) // 3)):
        raise DomainError("图片须为不超过 1 MiB 的 Base64 内容")
    if not isinstance(supplied, str) or not re.fullmatch("[0-9a-fA-F]{64}", supplied):
        raise DomainError("图片缺少有效的 SHA-256")
    try:
        data = base64.b64decode(raw, validate=True)
        if not data or len(data) > MAX_ASSET_BYTES:
            raise ValueError("asset bytes")
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            media, dims = "image/png", _png(data)
        elif data.startswith(b"\xff\xd8"):
            media, dims = "image/jpeg", _jpeg(data)
        elif data.startswith(b"RIFF"):
            media, dims = "image/webp", _webp(data)
        else:
            raise ValueError("unsupported format")
    except (ValueError, binascii.Error, zlib.error, struct.error):
        raise DomainError("图片无效；请提交有效的 PNG、JPEG 或静态 WebP 文件") from None
    actual = hashlib.sha256(data).hexdigest()
    if actual != supplied.lower():
        raise DomainError("图片 SHA-256 不匹配，未保存", 409)
    return data, {"media_type": media, "sha256": actual, "byte_size": len(data), "width": dims[0], "height": dims[1]}


def _get_asset(cx, reward_id):
    r = cx.execute("""SELECT media_type,sha256,byte_size,width,height,payload
                      FROM studio_assets WHERE reward_id=?""", (reward_id,)).fetchone()
    if not r:
        raise DomainError("此奖励没有已保存的图片素材", 404)
    info = dict(zip(("media_type", "sha256", "byte_size", "width", "height"), r[:-1]))
    data = r[-1]
    if len(data) != info["byte_size"] or hashlib.sha256(data).hexdigest() != info["sha256"]:
        raise DomainError("保存的素材无法核验，请勿将其视为已成功交付", 503)
    return info, data


def _expired(studio, now):
    return studio["state"] == "generating" and now >= datetime.fromisoformat(studio["expires_at"])


def _context(core, cx, reward, protocol, now):
    goal = core._get(cx, "goals", reward["goal_id"]) or {}
    survey = protocol.get("survey") or {}
    preferences = next((survey[k] for k in ("rewards", "reward_preference", "奖励偏好") if k in survey), "")
    stage = (reward.get("studio") or {}).copy()
    if stage and _expired(stage, now):
        stage = {**stage, "state": "failed", "reason": "timed_out"}
    progress = {k: reward[k] for k in ("score", "threshold", "period") if k in reward}
    counts_periods = reward.get("tier") == "monthly" or (reward.get("tier") == "weekly" and goal.get("cadence") == "daily")
    progress["unit"] = "达标周期" if counts_periods else goal.get("unit", "")
    history = []
    for old in reversed(core._all(cx, "rewards")):
        if (old["id"] != reward["id"] and old["goal_id"] == reward["goal_id"] and old["status"] == "claimed"):
            history.append({"title": old["title"], "tier": old["tier"],
                            "format": (old.get("studio") or {}).get("format", "legacy"),
                            "status": (old.get("studio") or {}).get("state", "published")})
            if len(history) == 4:
                break
    return {
        "reward": {k: reward[k] for k in ("id", "title", "tier", "type", "status", "unlocked_at") if k in reward},
        "goal": {"id": reward["goal_id"], "name": goal.get("name", "")},
        "progress": progress,
        "preferences": {"reward_preference": preferences},
        "role_reference": reward.get("role_reference", ""),
        "history": history,
        "studio": {k: stage[k] for k in ("state", "attempt_id", "expires_at", "format", "reason", "asset") if k in stage},
        "request": "用原有 AI 的表达与用户约定创作奖励；如果约定需要图像，图片提示词不能当成实物。",
        "boundaries": ["不附加对原有 AI 的人格设定", "不用未获准的角色或私人素材",
                       "不因未完成任务撤回普通交流或关心", "只确认实际生成、保存及可读取的内容"],
    }


def handle(core, cx, action, data):
    reward_id = _value(data.get("reward_id", ""), "奖励编号", 240)
    reward = core._get(cx, "rewards", reward_id)
    if not reward:
        raise DomainError("奖励尚未解锁或不存在", 404)
    protocol = core._protocol(cx, required=True)
    now = core._now(protocol)
    studio = reward.get("studio")
    if action == "reward_context":
        return _context(core, cx, reward, protocol, now)
    if action == "reward_asset":
        info, payload = _get_asset(cx, reward_id)
        return {"reward_id": reward_id, **info, "asset_base64": base64.b64encode(payload).decode("ascii")}
    stamp = now.isoformat(timespec="seconds")

    def persist(stage):
        reward["studio"] = stage
        core._put(cx, "rewards", reward_id, reward)
        return reward

    if action == "reward_begin":
        request_id = _value(data.get("request_id", ""), "请求编号", 128)
        old = cx.execute("SELECT reward_id,attempt_id FROM studio_requests WHERE request_id=?", (request_id,)).fetchone()
        if old:
            if old[0] == reward_id and studio and old[1] == studio["attempt_id"]:
                if _expired(studio, now):
                    return persist({**studio, "state": "failed", "failed_at": stamp, "reason": "timed_out"})
                return reward
            raise DomainError("这是另一项奖励或旧尝试的请求编号", 409)
        if reward["status"] == "claimed" or (studio and studio["state"] in {"generated", "published", "collected"}):
            raise DomainError("奖励已经生成或发放，不得重新覆盖", 409)
        if studio and studio["state"] == "generating" and not _expired(studio, now):
            raise DomainError("另一个会话已开始生成，请先读取状态，勿并行发放", 409)
        attempt = uuid.uuid4().hex
        cx.execute("INSERT INTO studio_requests VALUES(?,?,?)", (request_id, reward_id, attempt))
        return persist({"state": "generating", "attempt_id": attempt, "started_at": stamp,
                        "expires_at": (now + ATTEMPT_WINDOW).isoformat(timespec="seconds"),
                        "attempt_count": (studio or {}).get("attempt_count", 0) + 1})

    if not studio:
        raise DomainError("该奖励尚未开始新版创作流程", 409)
    if action == "reward_collect":
        if studio["state"] == "collected":
            return reward
        if studio["state"] != "published":
            raise DomainError("先发放，再收藏", 409)
        return persist({**studio, "state": "collected", "collected_at": stamp})

    if _value(data.get("attempt_id", ""), "尝试编号", 80) != studio["attempt_id"]:
        raise DomainError("尝试编号已过期或属于另一个会话", 409)
    if action == "reward_fail":
        reason = data.get("reason")
        if not isinstance(reason, str) or reason not in FAILURES:
            raise DomainError("请提交支持的失败原因，不要粘贴凭证或诊断日志")
        if studio["state"] == "failed" and studio["reason"] == reason:
            return reward
        if studio["state"] != "generating":
            raise DomainError("不能覆盖已生成或已失败的奖励", 409)
        return persist({**studio, "state": "failed", "failed_at": stamp, "reason": reason})
    if action == "reward_publish":
        if studio["state"] in {"published", "collected"}:
            return reward
        if studio["state"] != "generated":
            raise DomainError("缺少已生成并核验的奖励内容", 409)
        if studio.get("asset"):
            _get_asset(cx, reward_id)
        reward.update(status="claimed", claimed_at=stamp)
        return persist({**studio, "state": "published", "published_at": stamp})
    if action != "reward_finish":
        raise DomainError("未知奖励操作", 404)
    if studio["state"] not in {"generating", "generated", "published", "collected"} or _expired(studio, now):
        raise DomainError("生成已超时或失败，请用新的请求编号重试", 409)
    kind = data.get("format")
    if not isinstance(kind, str) or kind not in FORMATS:
        raise DomainError("支持的格式为 story、image 或 mixed")
    content = _value(data.get("content", ""), "宿主创作文本", 12000, required=kind in {"story", "mixed"})
    if kind in {"image", "mixed"}:
        if not data.get("asset_base64"):
            raise DomainError("缺少实际图片；提示词或外部链接不算已生成")
        payload, info = _decode(data.get("asset_base64"), data.get("asset_sha256"))
    else:
        if "asset_base64" in data or "asset_sha256" in data:
            raise DomainError("含图片的奖励请选择 image 或 mixed")
        payload, info = None, None
    if studio["state"] != "generating":
        if (studio["format"], reward["content"], studio.get("asset")) == (kind, content, info):
            if info:
                _get_asset(cx, reward_id)
            return reward
        raise DomainError("奖励内容已经保存，不会覆盖", 409)
    if info:
        total = cx.execute("SELECT COALESCE(SUM(byte_size),0) FROM studio_assets").fetchone()[0]
        if total + info["byte_size"] > MAX_PROFILE_ASSET_BYTES:
            raise DomainError("当前档案的素材总容量已满", 413)
        cx.execute("INSERT INTO studio_assets VALUES(?,?,?,?,?,?,?)",
                   (reward_id, info["media_type"], info["sha256"], info["byte_size"], info["width"], info["height"], payload))
        _get_asset(cx, reward_id)  # Verify exact persisted bytes before announcing generation.
    reward.update(content=content, asset_ref=None)
    return persist({**studio, "state": "generated", "format": kind, "generated_at": stamp, "asset": info})
