from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
MARKDOWN_LINK = re.compile(r"\[[^\]\n]+\]\(\s*(?:<([^>\n]+)>|([^\s)]+))")


class DocumentationTests(unittest.TestCase):
    def test_local_markdown_links_point_to_existing_paths(self):
        documents = sorted([*ROOT.glob("*.md"), *(ROOT / ".agents").rglob("*.md")])
        for document in documents:
            for angle_target, plain_target in MARKDOWN_LINK.findall(document.read_text(encoding="utf-8")):
                target = urlsplit(angle_target or plain_target)
                if target.scheme or target.netloc or not target.path:
                    continue
                with self.subTest(document=document.relative_to(ROOT), target=target.path):
                    self.assertTrue((document.parent / unquote(target.path)).exists())
