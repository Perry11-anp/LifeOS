import json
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

from e2e_support import App, choose, isolated_browser, local_page, pick_date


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
def release_app(data_dir, port, *, executable=None, env=None):
    origin = f"http://127.0.0.1:{port}"
    with launch_release(data_dir, port, executable=executable, env=env) as process, isolated_browser() as browser:
        wait_for_release(origin, [process])
        page, external_requests = local_page(browser, origin)
        if page.goto(origin).status != 200:
            raise AssertionError("Packaged LifeOS did not open its home page")
        expect(page.get_by_role("heading", name="今日计划", exact=True)).to_be_visible()
        # Let the page finish fetching its startup resources before tests seed the profile via API.
        page.wait_for_load_state("networkidle")
        yield App(page, origin)
        if external_requests:
            raise AssertionError(f"Unexpected non-local requests: {external_requests}")


def seed_acceptance_profile(app):
    today = date.today()
    scheduled = today.isoformat()
    month = scheduled[:7]
    dream = app.create("dreams", title="弹奏音乐")
    annual = app.create("annual-goals", title="弹熟三首乐曲", year=today.year, dreamId=dream)
    goal = app.create("month-goals", title="练习第一首", annualGoalId=annual, month=month)
    practice = app.create(
        "actions", kind="practice", title="慢练指法", skillId=app.create("skills", name="钢琴"), monthGoalId=goal, date=scheduled,
    )
    app.send("patch", f"actions/{practice}", result={"minutes": 25, "practicedOn": scheduled, "feedback": "小节之间放松手腕"})
    app.send("patch", "wealth-cash-flow", month=month, income=800_000, expenses=500_000)
    asset = app.create("wealth-items", name="储蓄", kind="asset")
    app.send("patch", "wealth-review", month=month, operation="confirm", balances={str(asset): 650_000})
    for day, value in ((today - timedelta(days=1), 7100), (today, 7075)):
        app.create("health-records", kind="weight", date=day.isoformat(), value=value)
    app.send("patch", "settings", homeSummaries=["annual-plan", "wealth", "practice"])
    return {"date": scheduled, "year": today.year, "annualId": annual}


def verify_acceptance_profile(app, sample):
    page = app.page
    expect(page.get_by_role("heading", name="今日计划")).to_be_visible()
    if sample["date"] != date.today().isoformat():
        pick_date(page, "查看日期", sample["date"])
    practice = app.row("慢练指法")
    expect(practice).to_have_count(1)
    expect(practice.get_by_role("checkbox")).to_be_checked()
    practice.get_by_role("link", name="查看来源").click()
    expect(page.get_by_text("小节之间放松手腕", exact=True).first).to_be_visible()
    page.get_by_role("link", name="查看月目标").click()
    expect(page.get_by_role("link", name="练习第一首", exact=True)).to_have_attribute("aria-expanded", "true")
    app.navigate("财富管理")
    choose(page, "查看年份", f"{sample['year']} 年")
    choose(page, "录入月份", f"{int(sample['date'][5:7])}月")
    expect(app.region("月度收支")).to_contain_text("结余 ¥3,000.00")
    expect(app.region("月末资产负债")).to_contain_text("¥6,500.00")
    app.navigate("首页总览")
    expect(app.region("板块入口").get_by_role("heading", level=3)).to_have_text(["年度计划", "财富管理", "刻意练习"])
    app.navigate("健康管理")
    expect(page.get_by_role("img", name="体重趋势")).to_be_visible()
    app.navigate("首页总览")


def state_across_reboot(state_dir, boot_time, *, verification):
    marker = state_dir / "verification.json"
    if verification:
        state = json.loads(marker.read_text(encoding="utf-8"))
        if boot_time == state["boot"]:
            raise SystemExit("Windows has not restarted since the test profile was prepared.")
        with release_app(state_dir / "profile", state["port"]) as app:
            verify_acceptance_profile(app, state["sample"])
            app.add_action("实际重启后保存")
            app.page.reload()
            expect(app.row("实际重启后保存")).to_be_visible()
        print(f"Verified Windows reboot: {state['boot']} -> {boot_time}")
        return
    state_dir.mkdir(parents=True, exist_ok=False)
    port = available_port()
    with release_app(state_dir / "profile", port) as app:
        sample = seed_acceptance_profile(app)
        app.page.reload()
        verify_acceptance_profile(app, sample)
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
        endpoints = ("actions", "settings", "planning", "practice", "career", "health-records", "wealth", "learning", "hobbies", "moments", "journal")

        def snapshot(app):
            state = {}
            for endpoint in endpoints:
                response = app.page.request.get(f"{app.origin}/api/{endpoint}")
                self.assertTrue(response.ok, f"{endpoint}: {response.text()}")
                state[endpoint] = response.json()
            return state

        with TemporaryDirectory(prefix="lifeos-reset-release-") as directory:
            root = Path(directory)
            profile = root / "profile"
            archive = root / "before-reset.lifeos"
            port = available_port()
            with release_app(profile, port) as app:
                page = app.page
                empty = snapshot(app)
                sample = seed_acceptance_profile(app)
                app.create("career-todos", projectId=app.create("career-projects", name="需要清空的项目"), title="需要清空的任务")
                direction = app.create("learning-directions", name="需要清空的学习方向")
                app.create("learning-resources", directionId=direction, name="需要清空的资料", kind="book", status="planned")
                app.create("moments", title="需要清空的时刻", year=sample["year"])
                app.create("journal-entries", date=sample["date"], other="需要清空的日记")
                png = page.get_by_role("heading", name="今日计划").screenshot()
                artwork = app.send(
                    "post", "hobby-entries", hobbyId=app.create("hobbies", name="需要清空的爱好"), name="需要清空的图片", kind="work",
                    date=sample["date"], image={"name": "reset.png", "data": b64encode(png).decode("ascii")},
                )
                image_url = f"{app.origin}/api/attachments/{artwork['attachmentId']}"
                self.assertEqual(page.request.get(image_url).body(), png)
                filled = snapshot(app)
                for endpoint in endpoints:
                    self.assertNotEqual(filled[endpoint], empty[endpoint], endpoint)

                app.navigate("数据与设置")
                with page.expect_download() as download:
                    app.button("导出完整备份").click()
                download.value.save_as(archive)
                backup = archive.read_bytes()

                start = app.button("重置所有信息", app.region("重置所有信息"))
                form = app.dialog("重置所有信息")
                phrase = form.get_by_role("textbox", name="确认文字")
                confirm = app.button("确认重置", form)
                start.click()
                expect(form.get_by_role("alert")).to_contain_text("此操作不可撤销。")
                expect(confirm).to_be_disabled()
                phrase.fill("重置所有设置")
                expect(confirm).to_be_disabled()
                app.button("取消", form).click()
                app.button("放弃").click()
                expect(form).to_have_count(0)
                self.assertEqual(snapshot(app), filled)

                start.click()
                expect(phrase).to_have_value("")
                phrase.fill("重置所有信息")
                confirm.click()
                expect(app.toast("所有信息已重置")).to_be_visible()
                self.assertEqual(snapshot(app), empty)
                self.assertEqual(page.request.get(image_url).status, 404)
                self.assertEqual(archive.read_bytes(), backup)

            with release_app(profile, port) as app:
                self.assertEqual(snapshot(app), empty)
                app.navigate("数据与设置")
                summaries = app.region("首页摘要").get_by_role("switch")
                expect(summaries).to_have_count(len(empty["settings"]["homeSummaries"]))
                for option in summaries.all():
                    expect(option).to_be_checked()
                app.navigate("首页总览")
                app.add_action("重置后可以重新记录")

    def test_navigation_at_desktop_and_phone_widths(self):
        routes = {
            "首页总览": "/", "成功日记": "/journal", "人生理想": "/dreams", "年度计划": "/annual-plan",
            "事业发展": "/career", "健康管理": "/health", "财富管理": "/wealth",
            "刻意练习": "/practice", "终身学习": "/learning", "兴趣爱好": "/hobbies",
            "重要时刻": "/moments", "数据与设置": "/settings",
        }
        with TemporaryDirectory() as directory, release_app(Path(directory), available_port()) as app:
            page, origin = app.page, app.origin
            page.emulate_media(reduced_motion="reduce")
            sidebar = page.locator("aside")
            toggle = page.locator('button[aria-controls="main-navigation"]')
            tabs = page.get_by_role("navigation", name="底部导航")
            for width, sidebar_width in ((1280, 216), (768, 60)):
                with self.subTest(width=width):
                    page.set_viewport_size({"width": width, "height": 844})
                    expect(tabs).to_have_count(0)
                    expect(sidebar).to_have_css("width", f"{sidebar_width}px")
                    for label, path in routes.items():
                        sidebar.get_by_role("link", name=label, exact=True).click()
                        expect(page).to_have_url(f"{origin}/#{path}")

            toggle.click()
            page.reload()
            expect(toggle).to_have_attribute("aria-expanded", "true")
            expect(sidebar).to_have_css("width", "216px")
            primary_labels = {"首页总览": "首页", "年度计划": "计划", "健康管理": "健康"}
            for width in (767, 390):
                with self.subTest(width=width):
                    page.set_viewport_size({"width": width, "height": 844})
                    expect(sidebar).to_have_count(0)
                    expect(toggle).to_have_count(0)
                    expect(tabs).to_be_visible()
                    for label, path in routes.items():
                        if label in primary_labels:
                            link = tabs.get_by_role("link", name=primary_labels[label], exact=True)
                        else:
                            tabs.get_by_role("link", name="更多", exact=True).click()
                            link = page.get_by_role("navigation", name="更多功能").get_by_role("link", name=label, exact=True)
                        link.click()
                        expect(page).to_have_url(f"{origin}/#{path}")

                    app.button("新建", tabs).click()
                    sheet = app.dialog("新建")
                    sheet.get_by_role("link", name="新增事项").click()
                    expect(sheet).to_have_count(0)
                    expect(page.get_by_role("textbox", name="事项名称")).to_be_focused()

    def test_complete_backup_restored_into_blank_profile(self):
        guide = RELEASE.with_name("USER_GUIDE.txt")
        self.assertEqual(guide.read_bytes(), (ROOT / guide.name).read_bytes())
        port = available_port()
        with TemporaryDirectory(prefix="lifeos-full-") as directory:
            root = Path(directory)
            archive = root / "complete.lifeos"
            image = root / "artwork.png"
            with release_app(root / "source", port) as app:
                page = app.page
                sample = seed_acceptance_profile(app)
                app.send("patch", f"annual-goals/{sample['annualId']}", priority="本月优先")
                app.create("annual-goals", title="完成封面设计", year=sample["year"])
                app.navigate("人生理想")
                app.button("新建理想").click()
                form = app.dialog("新建理想")
                form.get_by_label("理想名称").fill("出版画册")
                app.submit(form, "保存理想")
                app.menu(app.button("关联年度目标"), "关联已有目标")
                app.dialog("关联已有目标").get_by_role("button", name="完成封面设计").click()
                expect(app.region("关联年度目标").get_by_role("link", name="完成封面设计")).to_be_visible()
                app.navigate("首页总览")
                page.get_by_role("heading", name="今日计划").screenshot(path=image)
                hobby = app.create("hobbies", name="水彩")
                direction = app.create("learning-directions", name="配色")
                app.create(
                    "learning-resources", directionId=direction, name="色彩基础", kind="book", status="active", notes="用灰纸对比颜色",
                )
                app.create("moments", title="第一次写生", year=sample["year"])
                app.create("journal-entries", date=sample["date"], feeling="踏实", wins="画完第一张水彩")
                app.create("career-projects", name="整理画册", status="active", delivery="初稿")
                app.navigate("事业发展")
                page.get_by_role("link", name="整理画册").click()
                todo = page.get_by_role("textbox", name="To Do 名称")
                todo.fill("选择封面")
                todo.press("Enter")
                page.get_by_role("checkbox", name="为「选择封面」标记完成").click()
                app.expect_progress(page.get_by_role("progressbar", name="项目任务进度"), 1, 1)
                app.create("career-contacts", name="同学", background="美术课认识")
                app.navigate("兴趣爱好")
                page.get_by_role("link", name="水彩", exact=True).click()
                app.menu(app.button("添加活动或作品"), "收藏作品")
                form = app.dialog("添加活动或作品")
                form.get_by_label("活动或作品名称").fill("练习作品")
                form.locator("input[type=file]").set_input_files(image)
                app.submit(form, "保存记录")
                picture = page.get_by_role("img", name="练习作品")
                expect(picture).to_be_visible()
                self.assertEqual(page.request.get(f"{app.origin}{picture.get_attribute('src')}").body(), image.read_bytes())
                endpoints = (
                    f"actions?date={sample['date']}", "settings", "planning", "practice",
                    "career", "health-records", "wealth", "learning", "hobbies", "moments", "journal",
                )
                expected = {path: page.request.get(f"{app.origin}/api/{path}").json() for path in endpoints}
                self.assertEqual(expected["hobbies"]["entries"][0]["hobbyId"], hobby)
                app.navigate("数据与设置")
                with page.expect_download() as download:
                    app.button("导出完整备份").click()
                download.value.save_as(archive)

            restored = root / "empty"
            with release_app(restored, port) as app:
                page = app.page
                self.assertEqual(page.request.get(f"{app.origin}/api/actions").json()["actions"], [])
                app.navigate("数据与设置")
                picker = page.locator("input[type=file]")
                picker.set_input_files({"name": "bad.lifeos", "mimeType": "application/octet-stream", "buffer": b"bad"})
                expect(app.toast("损坏")).to_be_visible()
                question = page.get_by_role("alertdialog", name="用这份备份替换当前数据？")
                picker.set_input_files(archive)
                app.button("取消", question).click()
                expect(question).to_have_count(0)
                self.assertEqual(page.request.get(f"{app.origin}/api/hobbies").json()["entries"], [])
                picker.set_input_files(archive)
                app.button("确认替换", question).click()
                expect(app.toast("备份已恢复")).to_be_visible()

            with release_app(restored, port) as app:
                page = app.page
                for path, records in expected.items():
                    self.assertEqual(page.request.get(f"{app.origin}/api/{path}").json(), records, path)
                verify_acceptance_profile(app, sample)
                app.navigate("财富管理")
                expect(app.region("月末资产负债")).to_be_visible()
                app.navigate("人生理想")
                expect(page.get_by_role("link", name="弹奏音乐", exact=True)).to_be_visible()
                page.get_by_role("link", name="出版画册", exact=True).click()
                expect(app.region("关联年度目标").get_by_role("link", name="完成封面设计")).to_be_visible()
                app.navigate("年度计划")
                expect(app.region("年度目标").get_by_role("listitem").filter(has_text="弹熟三首乐曲")).to_contain_text("本月优先")
                page.get_by_role("link", name="弹熟三首乐曲", exact=True).click()
                page.get_by_role("link", name="练习第一首", exact=True).click()
                expect(app.row("慢练指法").last).to_be_visible()
                app.navigate("事业发展")
                app.expect_progress(page.get_by_role("progressbar", name="项目任务进度"), 1, 1)
                app.navigate("刻意练习")
                expect(app.region("练习记录")).to_contain_text("慢练指法")
                app.navigate("终身学习")
                page.get_by_role("link", name="配色", exact=True).click()
                expect(app.region("配色")).to_contain_text("色彩基础")
                app.navigate("重要时刻")
                expect(app.region("成长时间线")).to_contain_text("第一次写生")
                app.navigate("成功日记")
                expect(page.get_by_role("main")).to_contain_text("画完第一张水彩")
                app.navigate("兴趣爱好")
                page.get_by_role("link", name="水彩", exact=True).click()
                picture = page.get_by_role("img", name="练习作品")
                expect(picture).to_be_visible()
                expect(picture).to_have_js_property("complete", True)
                self.assertGreater(picture.evaluate("(image) => image.naturalWidth"), 0)
                self.assertEqual(page.request.get(f"{app.origin}{picture.get_attribute('src')}").body(), image.read_bytes())
                app.navigate("首页总览")
                app.add_action("恢复后能继续记录")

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
                    app = App(page, origin)
                    self.assertEqual(page.goto(origin).status, 200)
                    expect(page.locator("body")).to_have_css(
                        "font-family", 'Geist, "PingFang SC", "Microsoft YaHei UI", "Microsoft YaHei", system-ui, sans-serif',
                    )
                    for label, control in (
                        ("成功日记", "写成功日记"),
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
                        app.navigate(label)
                        expect(app.button(control).first).to_be_visible()
                    app.navigate("首页总览")
                    app.add_action("取快递")
                    page.get_by_role("checkbox", name="为「取快递」标记完成").click()
                    done = page.get_by_role("checkbox", name="将「取快递」恢复为待完成")
                    expect(done).to_be_checked()
                    app.expect_progress(page.get_by_role("progressbar", name="事项完成进度"), 1, 1)
                    app.button("删除「取快递」").click()
                    app.button("取消", app.dialog("删除「取快递」？")).click()
                    expect(done).to_be_checked()
                    page.reload()
                    expect(done).to_be_checked()
                    self.assertEqual(external_requests, [])

            with release_app(data_dir, port) as app:
                page = app.page
                app.button("编辑「取快递」").click()
                form = app.dialog("编辑事项")
                form.get_by_label("事项名称").fill("下楼取快递")
                app.submit(form, "保存事项")
                done = page.get_by_role("checkbox", name="将「下楼取快递」恢复为待完成")
                expect(done).to_be_checked()
                page.reload()
                expect(done).to_be_checked()
                app.navigate("财富管理")
                cash_flow = app.region("月度收支")
                cash_flow.get_by_label("收入", exact=True).fill("8000")
                cash_flow.get_by_label("支出", exact=True).fill("5000")
                app.button("保存收支").click()
                expect(cash_flow).to_contain_text("结余 ¥3,000.00")
                app.navigate("健康管理")
                app.button("安排运动").first.click()
                form = app.dialog("安排运动")
                form.get_by_label("运动项目").fill("散步")
                app.submit(form, "保存运动安排")
                expect(page.get_by_role("checkbox", name="为「散步」标记完成")).to_be_visible()
                app.navigate("首页总览")
                page.get_by_role("checkbox", name="为「散步」标记完成").click()
                form = app.dialog("完成运动")
                form.get_by_label("运动时长（分钟）").fill("20")
                app.submit(form, "保存运动结果")
                exercise = app.row("散步")
                expect(exercise).to_contain_text("20 分钟")
                app.navigate("数据与设置")
                with page.expect_download() as download:
                    app.button("导出完整备份").click()
                backup = data_dir / "release.lifeos"
                download.value.save_as(backup)
                app.navigate("首页总览")
                app.add_action("备份后添加")
                app.navigate("数据与设置")
                page.locator("input[type=file]").set_input_files(backup)
                app.button("确认替换").click()
                expect(app.toast("备份已恢复")).to_be_visible()
                app.navigate("首页总览")
                expect(done).to_be_checked()
                expect(app.row("备份后添加")).to_have_count(0)
                expect(exercise).to_contain_text("20 分钟")
                app.navigate("财富管理")
                expect(cash_flow).to_contain_text("结余 ¥3,000.00")


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] in ("prepare-reboot", "verify-reboot"):
        action, release_path, state_path, boot = sys.argv[1:]
        RELEASE = Path(release_path)
        state_across_reboot(Path(state_path), boot, verification=action == "verify-reboot")
        sys.exit(0)
    if len(sys.argv) == 2:
        RELEASE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)
