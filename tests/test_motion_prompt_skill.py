import json
import os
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
