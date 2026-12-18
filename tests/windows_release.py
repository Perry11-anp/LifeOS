import json
import re
import socket
import subprocess
import time
import sys
import unittest
from base64 import b64encode
from contextlib import ExitStack, contextmanager
from datetime import date, timedelta
from pathlib import Path
from struct import Struct
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from playwright.sync_api import expect

from e2e_support import add_dream, isolated_browser, local_page


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "dist" / "LifeOS" / "LifeOS.exe"
HTTP = build_opener(ProxyHandler({}))


def available_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@contextmanager
def launch_release(data_dir, port, *, executable=None, env=None):
    command = [str(executable or RELEASE), "--no-browser", "--port", str(port)]
    if data_dir is not None:
        command.extend(["--data-dir", str(data_dir)])
    process = subprocess.Popen(command, env=env)
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=15)


def wait_for_release(origin, processes):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if all(process.poll() is not None for process in processes):
            raise AssertionError(f"All packaged launchers stopped: {[p.returncode for p in processes]}")
        try:
            with HTTP.open(f"{origin}/api/health", timeout=0.5) as response:
                if json.load(response).get("app") == "LifeOS":
                    return
        except (URLError, TimeoutError):
            pass
        time.sleep(0.1)
    raise AssertionError("Packaged application did not respond on its test port")


@contextmanager
def release_page(data_dir, port, *, executable=None, env=None):
    origin = f"http://127.0.0.1:{port}"
    with launch_release(data_dir, port, executable=executable, env=env) as process, isolated_browser() as browser:
        wait_for_release(origin, [process])
        page, external_requests = local_page(browser, origin)
        if page.goto(origin).status != 200:
            raise AssertionError("Packaged LifeOS did not open its home page")
        expect(page.get_by_role("heading", name="今日计划", exact=True)).to_be_visible()
        # Let the page finish fetching its startup resources before tests seed the profile via API.
        page.wait_for_load_state("networkidle")
        yield page, origin
        if external_requests:
            raise AssertionError(f"Unexpected non-local requests: {external_requests}")


def navigate(page, label):
    page.get_by_role("navigation").get_by_role("link", name=label, exact=True).click()


def save_api(page, path, values, method="POST"):
    response = page.request.fetch(f"{page.url.split('#')[0]}api/{path}", method=method, data=values)
    if not response.ok:
        raise AssertionError(f"{method} {path} failed ({response.status}): {response.text()}")
    return response.json()


def add_home_action(page, title):
    page.get_by_role("textbox", name="事项名称", exact=True).fill(title)
    page.get_by_role("button", name="添加事项", exact=True).click()
    expect(page.get_by_role("checkbox", name=f"为「{title}」标记完成")).to_be_visible()


def seed_acceptance_profile(page):
    today = date.today()
    scheduled = today.isoformat()
    month = scheduled[:7]
    dream = save_api(page, "dreams", {"title": "弹奏音乐"})
    annual = save_api(page, "annual-goals", {"title": "弹熟三首乐曲", "year": today.year, "dreamId": dream["id"]})
    goal = save_api(page, "month-goals", {"title": "练习第一首", "annualGoalId": annual["id"], "month": month})
    skill = save_api(page, "skills", {"name": "钢琴"})
    practice = save_api(page, "actions", {
        "kind": "practice", "title": "慢练指法", "skillId": skill["id"], "monthGoalId": goal["id"], "date": scheduled,
    })
    save_api(page, f"actions/{practice['id']}", {
        "result": {"minutes": 25, "practicedOn": scheduled, "feedback": "小节之间放松手腕"},
    }, "PATCH")
    save_api(page, "wealth-cash-flow", {"month": month, "income": 800_000, "expenses": 500_000}, "PATCH")
    asset = save_api(page, "wealth-items", {"name": "储蓄", "kind": "asset"})
    save_api(page, "wealth-review", {"month": month, "operation": "confirm", "balances": {str(asset["id"]): 650_000}}, "PATCH")
    for day, value in ((today - timedelta(days=1), 7100), (today, 7075)):
        save_api(page, "health-records", {"kind": "weight", "date": day.isoformat(), "value": value})
    save_api(page, "settings", {"homeSummaries": ["annual-plan", "wealth", "practice"]}, "PATCH")
    return {"date": scheduled, "year": today.year, "annualId": annual["id"]}


def verify_acceptance_profile(page, sample):
    expect(page.get_by_role("heading", name="今日计划")).to_be_visible()
    if sample["date"] != date.today().isoformat():
        page.get_by_label("查看日期").fill(sample["date"])
    practice = page.get_by_role("listitem").filter(has_text="慢练指法")
    expect(practice).to_have_count(1)
    expect(practice.get_by_role("checkbox")).to_be_checked()
    practice.get_by_role("link", name="查看来源").click()
    expect(page.get_by_text("小节之间放松手腕", exact=True).first).to_be_visible()
    page.get_by_role("link", name="查看月目标").click()
    expect(page.get_by_role("heading", name="练习第一首", exact=True)).to_be_visible()
    navigate(page, "财富管理")
    page.get_by_label("查看年份").fill(str(sample["year"]))
    page.get_by_role("button", name="切换年份").click()
    page.get_by_label("录入月份").select_option(sample["date"][:7])
    expect(page.get_by_text("本月结余 ¥3,000.00")).to_be_visible()
    expect(page.get_by_role("region", name="月末资产负债")).to_contain_text("已确认净资产 ¥6,500.00")
    navigate(page, "首页总览")
    expect(page.get_by_role("region", name="模块摘要").get_by_role("heading", level=3)).to_have_text(
        ["年度计划", "财富管理", "刻意练习"],
    )
    navigate(page, "健康管理")
    expect(page.get_by_role("img", name="体重趋势")).to_be_visible()
    navigate(page, "首页总览")


def state_across_reboot(state_dir, boot_time, *, verification):
    marker = state_dir / "verification.json"
    if verification:
        state = json.loads(marker.read_text(encoding="utf-8"))
        if boot_time == state["boot"]:
            raise SystemExit("Windows has not restarted since the test profile was prepared.")
        with release_page(state_dir / "profile", state["port"]) as (page, _):
            verify_acceptance_profile(page, state["sample"])
            add_home_action(page, "实际重启后保存")
            page.reload()
            daily = page.get_by_role("region", name="今日事项", exact=True)
            expect(daily.get_by_text("实际重启后保存", exact=True)).to_be_visible()
        print(f"Verified Windows reboot: {state['boot']} -> {boot_time}")
        return
    state_dir.mkdir(parents=True, exist_ok=False)
    port = available_port()
    with release_page(state_dir / "profile", port) as (page, _):
        sample = seed_acceptance_profile(page)
        page.reload()
        verify_acceptance_profile(page, sample)
    marker.write_text(json.dumps({"boot": boot_time, "port": port, "sample": sample}), encoding="utf-8")
    print(f"Prepared isolated reboot profile: {state_dir}")


class WindowsReleaseTest(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Requires Windows PE resources")
    def test_packaged_icon_matches_lifeos_artwork(self):
        from PyInstaller.utils.win32.icon import RT_GROUP_ICON, RT_ICON
        from PyInstaller.utils.win32.winresource import get_resources

        artwork = (ROOT / "assets" / "lifeos.ico").read_bytes()
        icon_header = Struct("<HHH")
        file_entry = Struct("<BBBBHHII")
        group_entry = Struct("<BBBBHHIH")
        reserved, icon_type, image_count = icon_header.unpack_from(artwork)
        self.assertEqual((reserved, icon_type), (0, 1))
        self.assertGreater(image_count, 0)

        resources = get_resources(str(RELEASE), (RT_GROUP_ICON, RT_ICON))
        icon_groups = resources.get(RT_GROUP_ICON, {})
        self.assertTrue(icon_groups, "LifeOS.exe has no Windows icon group")
        default_group = next(iter(icon_groups.values()))
        directory = next(iter(default_group.values()))
        self.assertEqual(directory[:icon_header.size], artwork[:icon_header.size])

        for index in range(image_count):
            source = file_entry.unpack_from(artwork, icon_header.size + index * file_entry.size)
            embedded = group_entry.unpack_from(directory, icon_header.size + index * group_entry.size)
            with self.subTest(size=source[0] or 256):
                self.assertEqual(embedded[:-1], source[:-1])
                image_size, image_offset = source[-2:]
                payload = artwork[image_offset:image_offset + image_size]
                self.assertIn(payload, resources[RT_ICON][embedded[-1]].values())

    def test_reset_warning_cancel_and_confirm_reopen_empty_profile(self):
        endpoints = ("actions", "settings", "planning", "practice", "career", "health-records", "wealth", "learning", "hobbies", "moments")

        def snapshot(page, origin):
            state = {}
            for endpoint in endpoints:
                response = page.request.get(f"{origin}/api/{endpoint}")
                self.assertTrue(response.ok, f"{endpoint}: {response.text()}")
                state[endpoint] = response.json()
            return state

        with TemporaryDirectory(prefix="lifeos-reset-release-") as directory:
            root = Path(directory)
            profile = root / "profile"
            archive = root / "before-reset.lifeos"
            port = available_port()
            with release_page(profile, port) as (page, origin):
                empty = snapshot(page, origin)
                sample = seed_acceptance_profile(page)
                project = save_api(page, "career-projects", {"name": "需要清空的项目"})
                save_api(page, "career-todos", {"projectId": project["id"], "title": "需要清空的任务"})
                direction = save_api(page, "learning-directions", {"name": "需要清空的学习方向"})
                save_api(page, "learning-resources", {
                    "directionId": direction["id"], "name": "需要清空的资料", "kind": "book", "status": "planned",
                })
                save_api(page, "moments", {"title": "需要清空的时刻", "year": sample["year"]})
                hobby = save_api(page, "hobbies", {"name": "需要清空的爱好"})
                png = page.get_by_role("heading", name="今日计划").screenshot()
                artwork = save_api(page, "hobby-entries", {
                    "hobbyId": hobby["id"], "name": "需要清空的图片", "kind": "work", "date": sample["date"],
                    "image": {"name": "reset.png", "data": b64encode(png).decode("ascii")},
                })
                image_url = f"{origin}/api/attachments/{artwork['attachmentId']}"
                self.assertEqual(page.request.get(image_url).body(), png)
                filled = snapshot(page, origin)
                for endpoint in endpoints:
                    self.assertNotEqual(filled[endpoint], empty[endpoint], endpoint)

                navigate(page, "数据与设置")
                with page.expect_download() as download:
                    page.get_by_role("button", name="导出完整备份").click()
                download.value.save_as(archive)
                backup = archive.read_bytes()

                reset = page.get_by_role("region", name="重置所有信息")
                start = reset.get_by_role("button", name="重置所有信息", exact=True)
                form = reset.get_by_role("form", name="确认重置所有信息")
                confirmation = form.get_by_role("textbox", name="输入确认文字")
                confirm = form.get_by_role("button", name="确认重置", exact=True)
                start.click()
                expect(reset.get_by_text("此操作不可撤销。", exact=False)).to_be_visible()
                expect(confirm).to_be_disabled()
                confirmation.fill("重置所有设置")
                expect(confirm).to_be_disabled()
                form.get_by_role("button", name="取消重置", exact=True).click()
                expect(form).to_have_count(0)
                self.assertEqual(snapshot(page, origin), filled)

                start.click()
                expect(confirmation).to_have_value("")
                confirmation.fill("重置所有信息")
                expect(confirm).to_be_enabled()
                confirm.click()
                expect(reset.get_by_text("所有信息已重置。", exact=True)).to_be_visible()
                self.assertEqual(snapshot(page, origin), empty)
                self.assertEqual(page.request.get(image_url).status, 404)
                self.assertEqual(archive.read_bytes(), backup)

            with release_page(profile, port) as (page, origin):
                self.assertEqual(snapshot(page, origin), empty)
                navigate(page, "数据与设置")
                summaries = page.get_by_role("region", name="首页摘要设置").get_by_role("checkbox")
                expect(summaries).to_have_count(len(empty["settings"]["homeSummaries"]))
                for option in summaries.all():
                    expect(option).to_be_checked()
                navigate(page, "首页总览")
                add_home_action(page, "重置后可以重新记录")

    def test_navigation_at_desktop_and_phone_widths(self):
        routes = {
            "首页总览": "/", "人生理想": "/dreams", "年度计划": "/annual-plan",
            "事业发展": "/career", "健康管理": "/health", "财富管理": "/wealth",
            "刻意练习": "/practice", "终身学习": "/learning", "兴趣爱好": "/hobbies",
            "重要时刻": "/moments", "数据与设置": "/settings",
        }
        with TemporaryDirectory() as directory, release_page(Path(directory), available_port()) as (page, origin):
            page.emulate_media(reduced_motion="reduce")
            toggle = page.locator('button[aria-controls="main-navigation"]')
            nav = page.get_by_role("navigation", name="主导航")
            tabs = page.get_by_role("navigation", name="底部导航")
            for width, sidebar_width in ((1280, 240), (768, 56)):
                with self.subTest(width=width):
                    page.set_viewport_size({"width": width, "height": 844})
                    expect(nav).to_be_visible()
                    expect(tabs).to_be_hidden()
                    expect(page.locator(".sidebar")).to_have_css("width", f"{sidebar_width}px")
                    for label, path in routes.items():
                        nav.get_by_role("link", name=label, exact=True).click()
                        expect(page).to_have_url(f"{origin}/#{path}")

            page.set_viewport_size({"width": 1280, "height": 844})
            toggle.click()
            page.reload()
            expect(toggle).to_have_attribute("aria-expanded", "false")
            expect(page.locator(".sidebar")).to_have_css("width", "56px")
            primary_labels = {"首页总览": "首页", "年度计划": "计划", "健康管理": "健康"}
            for width in (767, 390):
                with self.subTest(width=width):
                    page.set_viewport_size({"width": width, "height": 844})
                    expect(nav).to_be_hidden()
                    expect(toggle).to_be_hidden()
                    expect(tabs).to_be_visible()
                    for label, path in routes.items():
                        if label in primary_labels:
                            link = tabs.get_by_role("link", name=primary_labels[label], exact=True)
                        else:
                            tabs.get_by_role("link", name="更多", exact=True).click()
                            links = page.get_by_role("navigation", name="更多功能")
                            link = links.get_by_role("link", name=label, exact=True)
                        link.click()
                        expect(page).to_have_url(f"{origin}/#{path}")

                    tabs.get_by_role("button", name="新建", exact=True).click()
                    sheet = page.get_by_role("dialog", name="新建", exact=True)
                    expect(sheet).to_be_visible()
                    sheet.get_by_text("新增事项", exact=True).click()
                    expect(sheet).to_be_hidden()
                    expect(page.get_by_role("form", name="新增事项")).to_be_focused()

    def test_complete_backup_restored_into_blank_profile(self):
        guide = RELEASE.with_name("USER_GUIDE.txt")
        self.assertEqual(guide.read_bytes(), (ROOT / guide.name).read_bytes())
        port = available_port()
        with TemporaryDirectory(prefix="lifeos-full-") as directory:
            root = Path(directory)
            archive = root / "complete.lifeos"
            image = root / "artwork.png"
            with release_page(root / "source", port) as (page, origin):
                sample = seed_acceptance_profile(page)
                save_api(page, f"annual-goals/{sample['annualId']}", {"priority": "本月优先"}, "PATCH")
                save_api(page, "annual-goals", {"title": "完成封面设计", "year": sample["year"]})
                navigate(page, "人生理想")
                peek = add_dream(page, "出版画册")
                peek.get_by_role("combobox", name="已有年度目标").select_option(
                    label=f"{sample['year']} 年 · 完成封面设计",
                )
                peek.get_by_role("button", name="关联已有年度目标").click()
                expect(peek.get_by_role("link", name=re.compile("^完成封面设计"))).to_be_visible()
                peek.get_by_role("button", name="关闭预览").click()
                navigate(page, "首页总览")
                page.get_by_role("heading", name="今日计划").screenshot(path=image)
                hobby = save_api(page, "hobbies", {"name": "水彩"})
                direction = save_api(page, "learning-directions", {"name": "配色"})
                save_api(page, "learning-resources", {
                    "directionId": direction["id"], "name": "色彩基础", "kind": "book", "status": "active",
                    "notes": "用灰纸对比颜色",
                })
                save_api(page, "moments", {"title": "第一次写生", "year": sample["year"]})
                save_api(page, "career-projects", {"name": "整理画册", "status": "active", "delivery": "初稿"})
                navigate(page, "事业发展")
                page.get_by_role("link", name="整理画册").click()
                project = page.get_by_role("dialog", name="整理画册")
                project.get_by_role("textbox", name="To Do 名称", exact=True).fill("选择封面")
                project.get_by_role("button", name="添加 To Do").click()
                project.get_by_role("checkbox", name="选择封面").click()
                expect(project.get_by_role("progressbar", name="整理画册的任务进度")).to_have_attribute("value", "1")
                project.get_by_role("button", name="关闭预览").click()
                save_api(page, "career-contacts", {"name": "同学", "background": "美术课认识"})
                navigate(page, "兴趣爱好")
                page.get_by_role("link", name="水彩", exact=True).click()
                page.get_by_role("button", name="添加活动或作品").click()
                page.get_by_label("活动或作品名称").fill("练习作品")
                page.get_by_label("记录类型").select_option("work")
                page.get_by_label("作品图片").set_input_files(image)
                page.get_by_role("button", name="保存活动或作品").click()
                expect(page.get_by_role("img", name="练习作品")).to_be_visible()
                image_url = page.get_by_role("img", name="练习作品").get_attribute("src")
                self.assertEqual(page.request.get(f"{origin}{image_url}").body(), image.read_bytes())
                endpoints = (
                    f"actions?date={sample['date']}", "settings", "planning", "practice",
                    "career", "health-records", "wealth", "learning", "hobbies", "moments",
                )
                expected = {path: page.request.get(f"{origin}/api/{path}").json() for path in endpoints}
                self.assertEqual(expected["hobbies"]["entries"][0]["hobbyId"], hobby["id"])
                navigate(page, "数据与设置")
                with page.expect_download() as download:
                    page.get_by_role("button", name="导出完整备份").click()
                download.value.save_as(archive)

            restored = root / "empty"
            with release_page(restored, port) as (page, origin):
                self.assertEqual(page.request.get(f"{origin}/api/actions").json()["actions"], [])
                navigate(page, "数据与设置")
                picker = page.get_by_label("选择本地备份")
                picker.set_input_files({"name": "bad.lifeos", "mimeType": "application/octet-stream", "buffer": b"bad"})
                expect(page.get_by_role("alert")).to_be_visible()
                picker.set_input_files(archive)
                page.get_by_role("button", name="取消恢复").click()
                self.assertEqual(page.request.get(f"{origin}/api/hobbies").json()["entries"], [])
                picker.set_input_files(archive)
                page.get_by_role("button", name="确认替换").click()
                expect(page.get_by_text("备份已恢复。")).to_be_visible()

            with release_page(restored, port) as (page, origin):
                for path, records in expected.items():
                    self.assertEqual(page.request.get(f"{origin}/api/{path}").json(), records, path)
                navigate(page, "健康管理")
                expect(page.get_by_role("region", name="活动安排")).to_have_css("padding-top", "24px")
                navigate(page, "首页总览")
                verify_acceptance_profile(page, sample)
                navigate(page, "财富管理")
                expect(page.get_by_role("region", name="月度盘点看板")).to_be_visible()
                navigate(page, "人生理想")
                expect(page.get_by_role("link", name="弹奏音乐", exact=True)).to_be_visible()
                page.get_by_role("link", name="出版画册", exact=True).click()
                peek = page.get_by_role("dialog", name="出版画册")
                expect(peek.get_by_role("link", name=re.compile("^完成封面设计"))).to_be_visible()
                peek.get_by_role("button", name="关闭预览").click()
                navigate(page, "年度计划")
                page.get_by_role("region", name="年度目标").get_by_role("link", name="弹熟三首乐曲").click()
                plan = page.get_by_role("dialog", name="弹熟三首乐曲")
                expect(plan.get_by_label("优先级")).to_have_value("本月优先")
                plan.get_by_role("link", name="练习第一首").click()
                expect(page.get_by_role("heading", name="练习第一首", level=1)).to_be_visible()
                expect(page.get_by_text("慢练指法", exact=True)).to_be_visible()
                navigate(page, "事业发展")
                expect(page.get_by_role("progressbar", name="整理画册的任务进度")).to_have_attribute("value", "1")
                navigate(page, "刻意练习")
                expect(page.get_by_role("group", name="练习看板").get_by_role("region", name="练习记录")).to_contain_text("慢练指法")
                navigate(page, "终身学习")
                page.get_by_role("link", name="配色", exact=True).click()
                expect(page.get_by_role("group", name="学习资料看板").get_by_role("region", name="在学")).to_contain_text("色彩基础")
                navigate(page, "重要时刻")
                expect(page.get_by_role("group", name="重要时刻看板")).to_contain_text("第一次写生")
                navigate(page, "兴趣爱好")
                page.get_by_role("link", name="水彩", exact=True).click()
                restored_image = page.get_by_role("group", name="活动与作品看板").get_by_role(
                    "region", name="作品",
                ).get_by_role("img", name="练习作品")
                expect(restored_image).to_be_visible()
                expect(restored_image).to_have_js_property("complete", True)
                self.assertGreater(restored_image.evaluate("(image) => image.naturalWidth"), 0)
                self.assertEqual(page.request.get(f"{origin}{restored_image.get_attribute('src')}").body(), image.read_bytes())
                navigate(page, "首页总览")
                add_home_action(page, "恢复后能继续记录")

    def test_packaged_start_reuse_and_persistence_with_external_requests_blocked(self):
        self.assertTrue(RELEASE.is_file(), f"Missing release: {RELEASE}")
        port = available_port()
        origin = f"http://127.0.0.1:{port}"
        with TemporaryDirectory(prefix="lifeos-release-") as directory:
            data_dir = Path(directory)
            with ExitStack() as running:
                processes = [running.enter_context(launch_release(data_dir, port)) for _ in range(2)]
                wait_for_release(origin, processes)
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline and all(p.poll() is None for p in processes):
                    time.sleep(0.1)
                self.assertCountEqual([p.poll() for p in processes], [None, 0])

                with isolated_browser() as browser:
                    page, external_requests = local_page(browser, origin)
                    self.assertEqual(page.goto(origin).status, 200)
                    expect(page.locator("body")).to_have_css(
                        "font-family",
                        'ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei UI", '
                        '"Microsoft YaHei", "Noto Sans CJK SC", sans-serif, "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji"',
                    )
                    expect(page.locator(".brand-mark")).to_be_visible()
                    for label, control in (
                        ("人生理想", "新建理想"),
                        ("年度计划", "新建年度目标"),
                        ("事业发展", "新建项目"),
                        ("健康管理", "安排运动"),
                        ("财富管理", "保存收支"),
                        ("刻意练习", "新增技能"),
                        ("终身学习", "新建学习方向"),
                        ("兴趣爱好", "新建爱好"),
                        ("重要时刻", "记录重要时刻"),
                        ("数据与设置", "导出完整备份"),
                    ):
                        navigate(page, label)
                        expect(page.get_by_role("button", name=control, exact=True).first).to_be_visible()
                    navigate(page, "首页总览")
                    page.get_by_role("textbox", name="事项名称", exact=True).fill("取快递")
                    page.get_by_role("button", name="添加事项", exact=True).click()
                    page.get_by_role("checkbox", name="为「取快递」标记完成").click()
                    expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
                    expect(page.get_by_role("progressbar", name="今日事项完成进度")).to_have_attribute("value", "1")
                    row = page.get_by_role("listitem").filter(has_text="取快递")
                    row.get_by_role("button", name="删除事项").click()
                    confirmation = page.get_by_role("alertdialog", name="删除「取快递」？")
                    expect(confirmation).to_contain_text("删除后无法恢复。")
                    self.assertTrue(confirmation.evaluate("element => element.matches(':modal')"))
                    confirmation.get_by_role("button", name="取消", exact=True).click()
                    expect(row.get_by_role("checkbox")).to_be_checked()
                    page.reload()
                    expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
                    self.assertEqual(external_requests, [])

            with launch_release(data_dir, port) as process, isolated_browser() as browser:
                wait_for_release(origin, [process])
                page, external_requests = local_page(browser, origin)
                self.assertEqual(page.goto(origin).status, 200)
                expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
                page.get_by_role("button", name="更正", exact=True).click()
                page.get_by_role("textbox", name="修改事项名称").fill("下楼取快递")
                page.get_by_role("button", name="保存更正").click()
                expect(page.get_by_role("checkbox", name="将「下楼取快递」恢复为待完成")).to_be_checked()
                page.reload()
                expect(page.get_by_role("checkbox", name="将「下楼取快递」恢复为待完成")).to_be_checked()
                nav = page.get_by_role("navigation")
                nav.get_by_role("link", name="财富管理", exact=True).click()
                page.get_by_label("本月收入（元）").fill("8000")
                page.get_by_label("本月支出（元）").fill("5000")
                page.get_by_role("button", name="保存收支").click()
                expect(page.get_by_text("本月结余 ¥3,000.00")).to_be_visible()
                nav.get_by_role("link", name="健康管理", exact=True).click()
                page.get_by_role("button", name="安排运动").click()
                page.get_by_label("安排的运动项目").fill("散步")
                page.get_by_role("button", name="保存运动安排").click()
                expect(page.get_by_role("list", name="待完成运动").get_by_text("散步")).to_be_visible()
                nav.get_by_role("link", name="首页总览", exact=True).click()
                exercise = page.get_by_role("listitem").filter(has_text="散步")
                exercise.get_by_role("button", name="完成运动").click()
                exercise.get_by_label("实际时长（分钟）").fill("20")
                exercise.get_by_role("button", name="保存运动结果").click()
                expect(exercise).to_contain_text("已完成 · 20 分钟")
                nav.get_by_role("link", name="数据与设置", exact=True).click()
                with page.expect_download() as download:
                    page.get_by_role("button", name="导出完整备份").click()
                backup = data_dir / "release.lifeos"
                download.value.save_as(backup)
                nav.get_by_role("link", name="首页总览", exact=True).click()
                page.get_by_role("textbox", name="事项名称", exact=True).fill("备份后添加")
                page.get_by_role("button", name="添加事项", exact=True).click()
                daily = page.get_by_role("region", name="今日事项", exact=True)
                expect(daily.get_by_text("备份后添加", exact=True)).to_be_visible()
                nav.get_by_role("link", name="数据与设置", exact=True).click()
                page.get_by_label("选择本地备份").set_input_files(backup)
                page.get_by_role("group", name="确认替换当前数据").get_by_role(
                    "button", name="确认替换",
                ).click()
                expect(page.get_by_text("备份已恢复。")).to_be_visible()
                nav.get_by_role("link", name="首页总览", exact=True).click()
                expect(page.get_by_role("checkbox", name="将「下楼取快递」恢复为待完成")).to_be_checked()
                expect(page.get_by_text("备份后添加", exact=True)).to_have_count(0)
                expect(exercise).to_contain_text("已完成 · 20 分钟")
                nav.get_by_role("link", name="财富管理", exact=True).click()
                expect(page.get_by_text("本月结余 ¥3,000.00")).to_be_visible()
                self.assertEqual(external_requests, [])


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] in ("prepare-reboot", "verify-reboot"):
        action, release_path, state_path, boot = sys.argv[1:]
        RELEASE = Path(release_path)
        state_across_reboot(Path(state_path), boot, verification=action == "verify-reboot")
        sys.exit(0)
    if len(sys.argv) == 2:
        RELEASE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)
