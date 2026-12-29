import re
import unittest

from playwright.sync_api import expect

from e2e_support import PHONE, BrowserTest


CHINESE = re.compile(r"[\u4e00-\u9fff]")
PAGES = [
    "/", "/journal", "/dreams", "/annual-plan", "/career", "/health", "/wealth", "/practice", "/learning", "/hobbies", "/moments",
    "/settings", "/more",
]
# Everything a person reads or hears on the page, without the name each language has for itself.
TEXTS = """() => {
    const attributes = ['aria-label', 'placeholder', 'title', 'alt', 'aria-valuetext', 'aria-description']
    const texts = [document.title, document.body.innerText]
    for (const element of document.querySelectorAll('body *'))
        for (const name of attributes) if (element.hasAttribute(name)) texts.push(element.getAttribute(name))
    return texts.join('\\n').split('\\n').map((text) => text.trim()).filter((text) => text && text !== '中文')
}"""


class LanguageBrowserTest(BrowserTest):
    def fill(self):
        day = "2026-11-22"
        self.create("actions", title="Return the books")
        dream = self.create("dreams", title="Keep making things", targetDate="2030-01-01")
        goal = self.create("annual-goals", title="Five songs", year=2026, dreamId=dream, unit="songs", target=5, achieved=2)
        month = self.create("month-goals", annualGoalId=goal, month="2026-11", title="Third song")
        self.create("actions", title="Chorus", kind="plan", date=day, monthGoalId=month)
        project = self.create("career-projects", name="Portfolio", nextStep="Pick the pictures", actionDate=day)
        self.create("career-todos", projectId=project, title="Compress pictures")
        self.create("career-contacts", name="Tian", nextDate=day, frequency=30, language="en")
        self.create("health-schedules", name="Run", startsOn=day, intervalDays=7)
        self.create("health-records", kind="sleep", date=day, value=425)
        self.create("health-records", kind="weight", date="2026-11-10", value=7100)
        self.create("health-records", kind="weight", date=day, value=7000)
        self.create("wealth-items", name="Savings", kind="asset")
        self.create("actions", title="Slow scales", kind="practice", date=day, skillId=self.create("skills", name="Piano"))
        direction = self.create("learning-directions", name="Statistics")
        self.create("learning-resources", directionId=direction, name="Statistical Learning", kind="book", status="active")
        hobby = self.create("hobbies", name="Painting")
        self.create("hobby-entries", hobbyId=hobby, name="Window", kind="work", date=day, rating=8)
        self.create("moments", title="First show", year=2026)
        self.create("journal-entries", date="2026-10-31", feeling="Hopeful")
        self.create("journal-entries", date=day, feeling="Calm", wins="Finished the report", hope="Sleep in", other="A quiet evening")

    def assert_english(self, page):
        self.assertEqual([text for text in page.evaluate(TEXTS) if CHINESE.search(text)], [])

    def test_a_browser_in_english_never_shows_chinese(self):
        for state in ("empty", "filled"):
            if state == "filled":
                self.fill()
            for size, options in (("desktop", {}), ("phone", PHONE)):
                page = self.open_page(locale="en-US", **options)
                for path in PAGES:
                    with self.subTest(state=state, size=size, path=path):
                        page.goto(f"{self.origin}/#{path}")
                        expect(page.get_by_role("main").get_by_role("heading").first).to_be_visible()
                        expect(page.locator(".animate-pulse")).to_have_count(0)
                        self.assert_english(page)

    def test_a_browser_in_chinese_never_hears_english(self):
        # The labels the component library brings along are the ones that slip through.
        labels = """() => [...document.querySelectorAll('[aria-label], [aria-roledescription], [title]')]
            .flatMap((element) => ['aria-label', 'aria-roledescription', 'title'].map((name) => element.getAttribute(name)))
            .filter((label) => /[A-Za-z]{3,}/.test(label?.replace(/LifeOS|English/g, '') ?? ''))"""
        self.go("/")
        page = self.page
        page.get_by_role("button", name="查看日期").click()
        expect(self.button("下个月")).to_be_visible()
        self.assertEqual(page.evaluate(labels), [])
        page.keyboard.press("Escape")
        for path in PAGES:
            with self.subTest(path=path):
                self.go(path)
                expect(page.get_by_role("main").get_by_role("heading").first).to_be_visible()
                self.assertEqual(page.evaluate(labels), [])

    def test_the_language_changes_at_once_and_stays(self):
        self.go("/settings")
        page = self.page
        expect(page.locator("html")).to_have_attribute("lang", "zh-CN")
        page.get_by_role("radio", name="English", exact=True).check()
        expect(page.get_by_role("heading", name="Data & settings", level=1)).to_be_visible()
        expect(page.locator("html")).to_have_attribute("lang", "en")

        page.reload()
        self.go("/")
        expect(page.get_by_role("heading", name="Today", level=1)).to_be_visible()
        expect(page.get_by_text("Sunday, November 22, 2026")).to_be_visible()

        self.go("/settings")
        page.get_by_role("radio", name="中文", exact=True).check()
        expect(page.get_by_role("heading", name="数据与设置", level=1)).to_be_visible()

    def test_answers_of_the_server_are_translated(self):
        page = self.open_page("/wealth", locale="en-US")
        self.create("wealth-items", name="Savings", kind="asset")
        page.reload()
        self.button("Add an asset or debt", page).first.click()
        form = page.get_by_role("dialog")
        form.get_by_role("textbox").fill("Savings")
        form.get_by_role("button", name="Save", exact=True).click()
        expect(form.get_by_role("alert")).to_have_text("There is already one with this name and type.")


if __name__ == "__main__":
    unittest.main()
