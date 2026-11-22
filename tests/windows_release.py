import json
import socket
import subprocess
import time
import sys
import unittest
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from playwright.sync_api import expect

from e2e_support import isolated_browser, local_page


RELEASE = Path(__file__).resolve().parents[1] / "dist" / "LifeOS" / "LifeOS.exe"
HTTP = build_opener(ProxyHandler({}))


def available_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@contextmanager
def launch_release(data_dir, port):
    process = subprocess.Popen([
        str(RELEASE), "--no-browser", "--data-dir", str(data_dir), "--port", str(port),
    ])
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


class WindowsReleaseTest(unittest.TestCase):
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
                    page.get_by_role("textbox", name="事项名称", exact=True).fill("取快递")
                    page.get_by_role("button", name="添加事项", exact=True).click()
                    page.get_by_role("checkbox", name="为「取快递」标记完成").click()
                    expect(page.get_by_role("checkbox", name="将「取快递」恢复为待完成")).to_be_checked()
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
                for label, control in (
                    ("人生理想", "新建理想"),
                    ("年度计划", "新建年度目标"),
                    ("事业发展", "新建项目"),
                    ("刻意练习", "新增技能"),
                    ("终身学习", "新建学习方向"),
                    ("兴趣爱好", "新建爱好"),
                    ("重要时刻", "记录重要时刻"),
                ):
                    nav.get_by_role("link", name=label, exact=True).click()
                    expect(page.get_by_role("button", name=control, exact=True)).to_be_visible()
                nav.get_by_role("link", name="财富管理", exact=True).click()
                page.get_by_label("本月收入（元）").fill("8000")
                page.get_by_label("本月支出（元）").fill("5000")
                page.get_by_role("button", name="保存收支").click()
                expect(page.get_by_text("本月结余 ¥3,000.00")).to_be_visible()
                nav.get_by_role("link", name="健康管理", exact=True).click()
                page.get_by_role("button", name="安排运动").click()
                page.get_by_label("安排的运动项目").fill("散步")
                page.get_by_role("button", name="保存运动安排").click()
                expect(page.get_by_role("list", name="当日运动").get_by_text("散步")).to_be_visible()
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
                expect(page.get_by_text("备份后添加", exact=True)).to_be_visible()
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
    if len(sys.argv) == 2:
        RELEASE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)
