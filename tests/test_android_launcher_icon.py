import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ANDROID = "{http://schemas.android.com/apk/res/android}"


class AndroidLauncherIconTests(unittest.TestCase):
    def test_manifest_uses_mipmap_launcher_icon(self):
        manifest = ET.parse(ROOT / "mobile/android/app/src/main/AndroidManifest.xml").getroot()
        application = manifest.find("application")

        self.assertIsNotNone(application)
        self.assertEqual(application.get(f"{ANDROID}icon"), "@mipmap/ic_lifeos")

    def test_adaptive_icon_has_background_foreground_and_monochrome_layers(self):
        icon = ET.parse(
            ROOT / "mobile/android/app/src/main/res/mipmap-anydpi-v26/ic_lifeos.xml"
        ).getroot()

        self.assertEqual(icon.tag, "adaptive-icon")
        self.assertEqual(
            icon.find("background").get(f"{ANDROID}drawable"),
            "@color/lifeos_launcher_background",
        )
        self.assertEqual(
            icon.find("foreground").get(f"{ANDROID}drawable"),
            "@drawable/ic_lifeos_foreground",
        )
        self.assertEqual(
            icon.find("monochrome").get(f"{ANDROID}drawable"),
            "@drawable/ic_lifeos_monochrome",
        )

    def test_adaptive_icon_layers_have_centered_lifeos_marks(self):
        foreground = ET.parse(
            ROOT / "mobile/android/app/src/main/res/drawable/ic_lifeos_foreground.xml"
        ).getroot()
        monochrome = ET.parse(
            ROOT / "mobile/android/app/src/main/res/drawable/ic_lifeos_monochrome.xml"
        ).getroot()

        self.assertEqual(foreground.tag, "vector")
        self.assertEqual(foreground.get(f"{ANDROID}viewportWidth"), "108")
        self.assertTrue(foreground.findall("path")[0].get(f"{ANDROID}pathData"))
        self.assertEqual(monochrome.tag, "vector")
        self.assertTrue(monochrome.findall("path")[0].get(f"{ANDROID}pathData"))

    def test_legacy_launcher_icon_keeps_a_complete_vector_fallback(self):
        icon = ET.parse(ROOT / "mobile/android/app/src/main/res/mipmap/ic_lifeos.xml").getroot()

        self.assertEqual(icon.tag, "vector")
        self.assertEqual(icon.get(f"{ANDROID}viewportWidth"), "108")
        self.assertGreaterEqual(len(icon.findall("path")), 2)


if __name__ == "__main__":
    unittest.main()
