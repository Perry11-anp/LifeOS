from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from playwright.sync_api import Error, expect, sync_playwright

from backend.database import DATABASE_FILENAME
from backend.server import create_server


STATIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
PHONE = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}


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
    context = browser.new_context(**{"locale": "zh-CN", "service_workers": "block", **context_options})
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


class App:
    """An open LifeOS window and what a person does in it."""

    def __init__(self, page, origin):
        self.page = page
        self.origin = origin

    def go(self, path):
        self.page.goto(f"{self.origin}/#{path}")

    def navigate(self, label):
        self.page.get_by_role("navigation").get_by_role("link", name=label, exact=True).click()

    def send(self, method, resource, **fields):
        response = getattr(self.page.request, method)(f"{self.origin}/api/{resource}", data=fields)
        if not response.ok:
            raise AssertionError(f"{method} {resource} failed ({response.status}): {response.text()}")
        return response.json()

    def create(self, resource, **fields):
        return self.send("post", resource, **fields)["id"]

    def button(self, name, within=None):
        return (within or self.page).get_by_role("button", name=name, exact=True)

    def submit(self, form, name):
        """Presses the button that saves a form, and waits until it has closed. It is saved behind the page."""
        self.button(name, form).click()
        expect(form).to_have_count(0)

    def region(self, name):
        return self.page.get_by_role("region", name=name, exact=True)

    def dialog(self, name):
        """A form, or the small question beside the button that asked it."""
        return self.page.get_by_role("dialog", name=name, exact=True)

    def row(self, text):
        return self.page.get_by_role("main").get_by_role("listitem").filter(has_text=text)

    def toast(self, text, page=None):
        """What just happened, in the pill at the top. The text is also announced, so it is in the page twice."""
        return (page or self.page).locator("ol > li", has_text=text)

    def expect_progress(self, bar, value, maximum):
        expect(bar).to_have_attribute("aria-valuenow", str(value))
        expect(bar).to_have_attribute("aria-valuemax", str(maximum))

    def menu(self, opener, item):
        opener.click()
        self.page.get_by_role("menuitem", name=item, exact=True).click()

    def delete(self, button, name, large=False):
        """Presses a delete button and answers its question. Records that take others with them ask in a large dialog."""
        button.click()
        question = self.page.get_by_role("alertdialog" if large else "dialog", name=f"删除「{name}」？", exact=True)
        question.get_by_role("button", name="删除", exact=True).click()
        expect(question).to_have_count(0)

    def add_action(self, title):
        """Adds a to-do to the daily plan and waits until it is saved."""
        entry = self.page.get_by_role("textbox", name="事项名称", exact=True)
        entry.fill(title)
        entry.press("Enter")
        expect(self.page.get_by_role("checkbox", name=f"为「{title}」标记完成")).to_be_enabled()


class BrowserTest(unittest.TestCase, App):
    """An empty LifeOS on its own port with one open page. No page may ask another host for anything."""

    today = date(2026, 11, 22)
    page_options = {}

    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.database_path = self.directory / "profile" / DATABASE_FILENAME
        self.origin = self.serve(self.directory / "profile")
        self.browser = self.enterContext(isolated_browser())
        self.page = self.open_page(**self.page_options)

    def serve(self, data_dir):
        return self.enterContext(serving(create_server(
            "127.0.0.1", 0, data_dir=data_dir, static_dir=STATIC_DIR, today=lambda: self.today,
        )))

    def open_page(self, path=None, **options):
        page, external = local_page(self.browser, self.origin, **options)
        self.addCleanup(self.assertEqual, external, [])
        if path is not None:
            page.goto(f"{self.origin}/#{path}")
        return page

    def expect_reach(self, control, size=48):
        """A finger within `size` px around the middle of a control presses it, however small it looks."""
        control.scroll_into_view_if_needed()
        self.assertTrue(control.evaluate("""(element, reach) => {
            const pressed = element.closest('label') ?? element
            const reached = () => {
                const { left, top, width, height } = element.getBoundingClientRect()
                return [[0, 0], [-reach, 0], [reach, 0], [0, -reach], [0, reach]].every(([x, y]) =>
                    pressed.contains(document.elementFromPoint(left + width / 2 + x, top + height / 2 + y)))
            }
            // It may be behind one of the bars over the page; scrolling brings it out.
            if (!reached()) element.scrollIntoView({ block: 'center', behavior: 'instant' })
            return reached()
        }""", size / 2 - 1), control)


def choose(scope, label, option):
    """Picks an option in one of our selects."""
    scope.get_by_role("combobox", name=label).click()
    getattr(scope, "page", scope).get_by_role("option", name=option, exact=True).click()


def pick_date(scope, label, day):
    """Types a date into the calendar of a date field."""
    scope.get_by_role("button", name=label).click()
    type_date(scope, day)


def type_date(scope, day):
    typed = getattr(scope, "page", scope).get_by_role("textbox", name="输入日期")
    typed.fill(str(day))
    typed.press("Enter")
    expect(typed).to_have_count(0)
