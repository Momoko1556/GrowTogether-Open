"""Browser smoke test (optional Playwright). Runs only against a disposable profile."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import argparse
import json
import os
import sys
import struct
import zlib
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import make_server


def art_fixture():
    # Real PNG fixture, drawn here without dependencies or an image-generation claim.
    w, h = 384, 220
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            moon = (x - 272) ** 2 + (y - 81) ** 2 < 42 ** 2
            hill = y > 152 - 16 * ((x - 30) % 160) / 160 + 11 * ((x - 80) % 80) / 80
            rows.extend((223, 189, 117) if moon else (72, 103, 76) if hill else (28 + y//14, 54 + y//11, 45 + y//12))
    def chunk(k, v):
        return struct.pack("!I", len(v)) + k + v + struct.pack("!I", zlib.crc32(k + v))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack("!IIBBBBB", w,h,8,2,0,0,0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def run(chromium=None, screenshots=None):
    os.environ.pop("GROW_PROFILE_TOKENS", None)
    with TemporaryDirectory() as tmp, sync_playwright() as p:
        server = make_server(Path(tmp), 0)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        url = f"http://127.0.0.1:{server.server_port}"
        browser = p.chromium.launch(executable_path=chromium, headless=True,
                                    args=["--no-sandbox", "--disable-dev-shm-usage"])
        errors = []
        if screenshots:
            screenshots.mkdir(parents=True, exist_ok=True)
        try:
            page = browser.new_page(locale="zh-CN", viewport={"width": 1365, "height": 950},
                                    accept_downloads=True)
            page.on("pageerror", lambda event: errors.append(str(event)))
            page.goto(url)
            expect(page.get_by_role("heading", name="与你，一起长大。")).to_be_visible()
            page.get_by_role("button", name="开始需求调查").click()
            page.locator('[name="mentor_name"]').fill("林间导师（测试）")
            page.locator('[name="focus"]').fill("英语和轻运动")
            page.locator('[name="long_term"]').fill("形成可持续的学习与运动习惯")
            page.get_by_role("button", name="下一步：协作边界").click()
            page.locator('[name="style"]').select_option("幽默")
            page.locator('[name="intensity"]').select_option("3")
            page.locator('[name="reminder_time"]').fill("00:00")
            page.locator('[name="appearance"]').fill("深色针织外套和金边眼镜")
            page.locator('[name="privacy"]').fill("PRIVATE_FIXTURE_KEEP_LOCAL")
            for permission in ("allow_chat_checkins", "allow_chat_rewards", "allow_scheduled_reminders"):
                expect(page.locator(f'[name="{permission}"]')).not_to_be_checked()
            page.locator('[name="allow_chat_rewards"]').check()
            page.get_by_role("button", name="预览成长协作协议").click()
            page.get_by_role("checkbox").check()
            page.get_by_role("button", name="确认并保存协议").click()
            expect(page.get_by_role("heading", name="种下今天的一小步。")).to_be_visible()

            for name, category, unit, qty, cadence, reward in [
                ("英语 · 每日阅读", "学习", "分钟", "20", "daily", "双语书签"),
                ("健身 · 轻运动", "运动", "次", "3", "weekly", "林间运动纪念"),
            ]:
                page.get_by_role("button", name="新建目标").click()
                for key, val in [("name", name), ("unit", unit), ("target", qty), ("minimum", qty)]:
                    page.locator(f'[name="{key}"]').fill(val)
                page.locator('[name="category"]').select_option(category)
                page.locator('[name="cadence"]').select_option(cadence)
                page.locator('[name="reward_title"]').fill(reward)
                page.get_by_role("button", name="保存目标").click()
                expect(page.get_by_role("heading", name=name)).to_be_visible()
            england = page.locator("article").filter(has=page.get_by_role("heading", name="英语 · 每日阅读"))
            england.get_by_role("button", name="记一次").click()
            page.get_by_role("button", name="确认打卡").click()
            expect(england.get_by_text("20 / 20 分钟")).to_be_visible()
            page.get_by_role("link", name="目标管理").click()
            gym = page.locator("article").filter(has=page.get_by_role("heading", name="健身 · 轻运动"))
            gym.get_by_role("button", name="暂停").click()
            expect(gym.get_by_text("已暂停")).to_be_visible()
            gym.get_by_role("button", name="恢复").click()
            expect(gym.get_by_text("进行中")).to_be_visible()
            gym.get_by_role("button", name="记一次").click()
            page.locator('[name="quantity"]').fill("1")
            page.get_by_role("button", name="确认打卡").click()
            expect(gym.get_by_text("1 / 3 次")).to_be_visible()
            gym.get_by_role("button", name="记一次").click()
            page.locator('[name="quantity"]').fill("1")
            page.get_by_role("button", name="确认打卡").click()
            expect(page.get_by_role("heading", name="确认这是另一次吗？")).to_be_visible()
            page.get_by_role("button", name="使用原记录").click()
            expect(gym.get_by_text("1 / 3 次")).to_be_visible()
            gym.get_by_role("button", name="记一次").click()
            page.locator('[name="quantity"]').fill("1")
            page.get_by_role("button", name="确认打卡").click()
            page.get_by_role("button", name="确实是另一次").click()
            expect(gym.get_by_text("2 / 3 次")).to_be_visible()
            workout_history = page.locator(".history-row").filter(has_text="健身 · 轻运动").first
            workout_history.get_by_role("button", name="更正").click()
            page.locator('[name="reason"]').fill("测试：另一条不应保留")
            page.locator('[name="void"]').check()
            page.locator('[name="confirmed"]').check()
            page.get_by_role("button", name="保存更正").click()
            expect(gym.get_by_text("1 / 3 次")).to_be_visible()
            page.locator(".history-row").filter(has_text="已作废").get_by_role("button", name="历史").click()
            expect(page.get_by_text("测试：另一条不应保留")).to_be_visible()
            page.get_by_role("button", name="关闭").click()

            england.get_by_role("button", name="调整计划").click()
            page.locator('[name="target"]').fill("25")
            page.get_by_role("checkbox").check()
            page.get_by_role("button", name="确认新版本").click()
            expect(england.get_by_text("20 / 25 分钟")).to_be_visible()

            page.get_by_role("link", name="奖励收藏").click()
            page.get_by_role("button", name="准备奖励").click()
            page.locator('[name="format"]').select_option("mixed")
            page.locator('[name="content"]').fill("（测试作品）林间月色下的一枚双语书签。")
            page.locator('[name="asset"]').set_input_files({"name":"test-art.png","mimeType":"image/png","buffer":art_fixture()})
            page.locator('[name="verified"]').check()
            page.get_by_role("button", name="提交作品待发放").click()
            expect(page.get_by_text("已生成，待发放")).to_be_visible()
            page.get_by_role("button", name="预览并发放").click()
            expect(page.get_by_role("dialog").get_by_role("img", name="已保存的奖励插画")).to_be_visible()
            page.get_by_role("button", name="确认发放").click()
            expect(page.get_by_text("已发放，待收藏")).to_be_visible()
            page.get_by_role("button", name="收藏这份奖励").click()
            expect(page.get_by_text("已收藏", exact=True)).to_be_visible()
            expect(page.get_by_role("img", name="已保存的奖励插画")).to_be_visible()
            page.get_by_role("button", name="查看保存的图片").click()
            with page.expect_download() as event:
                page.get_by_role("link", name="下载已校验图片").click()
            assert Path(event.value.path()).read_bytes() == art_fixture()
            page.get_by_role("button", name="关闭").click()
            if screenshots:
                expect(page.locator("#notice")).to_be_hidden(timeout=7000)
                page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                page.screenshot(path=str(screenshots / "v2-rewards-desktop.png"), full_page=True)

            page.get_by_role("button", name="导师交接").click()
            context = page.locator('[name="copy"]').input_value()
            assert "英语 · 每日阅读" in context and "PRIVATE_FIXTURE_KEEP_LOCAL" not in context
            page.get_by_role("button", name="关闭").click()
            page.get_by_role("link", name="设置", exact=True).click()
            page.get_by_role("button", name="项目指引").click()
            assert "身份、人格" in page.locator('[name="copy"]').input_value()
            page.get_by_role("button", name="关闭").click()
            for decision, expected_notice in [("拒绝提议", "提议已拒绝"), ("批准并应用", "提议已应用")]:
                page.get_by_role("button", name="导入提议").click()
                page.locator('[name="proposal"]').fill(json.dumps({"action":"rest","payload":{"resting":True}}))
                page.get_by_role("button", name="先检查内容").click()
                page.get_by_role("button", name="放进待确认事项").click()
                expect(page.get_by_role("dialog").get_by_text("待确认提议不会在批准之前写入。",exact=False)).to_be_visible()
                assert page.request.post(url + "/api/dashboard", data={}).json()["result"]["rest_dates"] == []
                page.get_by_role("dialog").get_by_role("button", name="查看并决定").click()
                if screenshots and decision == "批准并应用":
                    expect(page.locator("#notice")).to_be_hidden(timeout=7000)
                    page.screenshot(path=str(screenshots / "v2-approval-desktop.png"), full_page=False)
                page.get_by_role("button", name=decision).click()
                expect(page.locator("#notice")).to_contain_text(expected_notice)
            assert len(page.request.post(url + "/api/dashboard", data={}).json()["result"]["rest_dates"]) == 1

            page.get_by_role("link", name="成长复盘").click()
            expect(page.get_by_role("heading", name="七天回望")).to_be_visible()
            expect(page.get_by_role("heading", name="成长趋势")).to_be_visible()
            page.get_by_role("link", name="成长面板").click()
            expect(page.get_by_role("button", name="结束休息")).to_be_visible()
            page.get_by_role("button", name="结束休息").click()
            expect(page.get_by_role("button", name="今天休息")).to_be_visible()
            if screenshots:
                expect(page.locator("#notice")).to_be_hidden(timeout=7000)
                page.screenshot(path=str(screenshots / "v2-dashboard-desktop.png"), full_page=True)

            mobile = browser.new_page(locale="zh-CN", viewport={"width": 390, "height": 844},
                                      device_scale_factor=2, is_mobile=True, has_touch=True)
            mobile.on("pageerror", lambda event: errors.append(str(event)))
            mobile.goto(url)
            expect(mobile.get_by_role("heading", name="英语 · 每日阅读")).to_be_visible()
            assert mobile.locator("body").evaluate("(el)=>el.scrollWidth===window.innerWidth"), "mobile horizontal overflow"
            mobile.get_by_role("link", name="目标管理").click()
            expect(mobile.get_by_text("20 / 25 分钟")).to_be_visible()
            mobile.get_by_role("link", name="成长面板").click()
            if screenshots:
                mobile.screenshot(path=str(screenshots / "v2-dashboard-mobile.png"), full_page=False)
            mobile.close()

            page.get_by_role("link", name="设置", exact=True).click()
            with page.expect_download() as event:
                page.get_by_role("button", name="导出数据").click()
            assert "英语 · 每日阅读" in json.dumps(json.loads(Path(event.value.path()).read_text()), ensure_ascii=False)
            page.get_by_role("button", name="删除全部数据").click()
            page.locator('[name="confirm"]').fill("DELETE")
            page.get_by_role("button", name="永久删除本档案数据").click()
            expect(page.get_by_role("heading", name="与你，一起长大。")).to_be_visible()
            assert not errors, errors
            print("PASS: browser onboarding/consent, goals, duplicates, correction audit, private handoff, proposal approve/reject, real PNG upload/readback/publish/collection, review, mobile, export/delete")
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            worker.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    run(args.chromium, args.screenshots)
