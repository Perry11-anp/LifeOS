from contextlib import contextmanager
from threading import Thread

from playwright.sync_api import Error, expect, sync_playwright


@contextmanager
def isolated_browser():
    args = [
        "--disable-background-networking",
        "--no-proxy-server",
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
        "--explicitly-allowed-ports=3659,5060,5061,6000,6566,6665,6666,6667,6668,6669,6697,10080",
    ]
    with sync_playwright() as playwright:
        launch_errors = []
        for channel in ("chrome", "msedge", None):
            try:
                browser = playwright.chromium.launch(channel=channel, args=args)
            except Error as error:
                launch_errors.append(str(error))
                continue
            try:
                yield browser
            finally:
                browser.close()
            return
        raise RuntimeError("Could not launch Chrome, Edge or Playwright Chromium:\n" + "\n".join(launch_errors))


def local_page(browser, origin, **context_options):
    context = browser.new_context(locale="zh-CN", service_workers="block", **context_options)
    external_requests = []

    def route_local_only(route):
        if route.request.url.startswith(f"{origin}/"):
            route.continue_()
        else:
            external_requests.append(route.request.url)
            route.abort()

    context.route("**/*", route_local_only)
    return context.new_page(), external_requests


@contextmanager
def serving(server):
    with server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()


def add_dream(page, title):
    """人生理想是页面化的板块：新建后在侧边预览里输入名称，按 Enter 创建。返回这条理想的预览面板。"""
    page.get_by_role("region", name="理想清单").get_by_role("button", name="新建理想").first.click()
    name = page.get_by_role("dialog", name="新理想").get_by_role("textbox", name="理想名称")
    name.fill(title)
    name.press("Enter")
    peek = page.get_by_role("dialog", name=title)
    expect(peek.get_by_role("button", name="更多操作")).to_be_visible()
    return peek
