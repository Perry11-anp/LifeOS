from contextlib import contextmanager
from threading import Thread

from playwright.sync_api import Error, sync_playwright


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
