import json
import os
import re
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


CLI = (
    Path(__file__).resolve().parents[1]
    / ".agents"
    / "skills"
    / "motion-prompt"
    / "scripts"
    / "motion-prompt.mjs"
)
class MotionPromptDocumentationTests(unittest.TestCase):
    def test_skill_references_resolve_from_each_document(self):
        root = CLI.parents[1]
        entry = root / "SKILL.md"
        for name in ("cli", "selection", "porting", "troubleshooting"):
            self.assertIn(f"(references/{name}.md)", entry.read_text(encoding="utf-8"))
        for doc in (entry, *root.glob("references/*.md")):
            for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                if "://" not in link and not link.startswith("#"):
                    with self.subTest(doc=doc.name, link=link):
                        self.assertTrue((doc.parent / link.split("#")[0]).is_file())


NODE = shutil.which("node")


@unittest.skipUnless(NODE, "Motion Prompt requires Node.js")
class MotionPromptSkillTests(unittest.TestCase):
    def test_search_reads_local_catalog_and_filters_by_pack(self):
        catalog = {
            "version": "fixture",
            "elements": [
                {"id": "001", "pack": "ui", "name": "Fade Menu"},
                {"id": "002", "pack": "motion", "name": "Fade Title"},
            ],
        }
        with TemporaryDirectory() as directory:
            (Path(directory) / "catalog.json").write_text(
                json.dumps(catalog), encoding="utf-8"
            )
            result = subprocess.run(
                [NODE, str(CLI), "search", "fade", "--pack", "ui"],
                cwd=directory,
                env={
                    **os.environ,
                    "MOTION_PROMPT_BASE": ".",
                    "MOTION_PROMPT_CACHE": ".cache",
                },
                capture_output=True,
                encoding="utf-8",
                timeout=10,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("#001", result.stdout)
        self.assertIn("Fade Menu", result.stdout)
        self.assertNotIn("#002", result.stdout)

    def test_prompt_writes_multiple_selected_elements_to_output_directory(self):
        catalog = {"elements": [{"id": "012"}, {"id": "045"}]}
        prompts = {
            "012": "Reveal the title one character at a time.\n",
            "045": "Move the camera steadily toward the subject.\n",
        }
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
            prompt_source = root / "en" / "p"
            prompt_source.mkdir(parents=True)
            for element_id, prompt in prompts.items():
                (prompt_source / f"{element_id}.txt").write_text(prompt, encoding="utf-8")
            output = root / "output"

            result = subprocess.run(
                [
                    NODE, str(CLI), "prompt", "https://showheyohtaki.github.io/motion-prompt/#045",
                    "#012", "--lang", "en", "--out", str(output),
                ],
                cwd=root,
                env={**os.environ, "MOTION_PROMPT_BASE": "."},
                capture_output=True,
                encoding="utf-8",
                timeout=10,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                [Path(line).name for line in result.stdout.splitlines()],
                ["045-prompt.txt", "012-prompt.txt"],
            )
            for element_id, prompt in prompts.items():
                self.assertEqual((output / f"{element_id}-prompt.txt").read_text(encoding="utf-8"), prompt)
