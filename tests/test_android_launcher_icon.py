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
        foreground_paths = foreground.findall("path")
        monochrome_paths = monochrome.findall("path")

        self.assertEqual(foreground.tag, "vector")
        self.assertEqual(foreground.get(f"{ANDROID}viewportWidth"), "108")
        self.assertEqual(len(foreground_paths), 2)
        self.assertEqual(
            foreground_paths[0].get(f"{ANDROID}pathData"),
            "M38,38 L38,72 L72,72",
        )
        self.assertEqual(foreground_paths[0].get(f"{ANDROID}strokeColor"), "#F7F4EB")
        self.assertEqual(foreground_paths[0].get(f"{ANDROID}strokeWidth"), "12")
        self.assertEqual(foreground_paths[0].get(f"{ANDROID}strokeLineCap"), "round")
        self.assertEqual(foreground_paths[0].get(f"{ANDROID}strokeLineJoin"), "round")
        self.assertEqual(
            foreground_paths[1].get(f"{ANDROID}pathData"),
            "M56,30 H70 A6,6 0,0 1,76 36 V52 A6,6 0,0 1,70 58 H56 A6,6 0,0 1,50 52 V36 A6,6 0,0 1,56 30 Z",
        )
        self.assertEqual(foreground_paths[1].get(f"{ANDROID}fillColor"), "#83B5A6")
        self.assertEqual(monochrome.tag, "vector")
        self.assertEqual(len(monochrome_paths), 2)
        self.assertEqual(
            monochrome_paths[0].get(f"{ANDROID}pathData"),
            foreground_paths[0].get(f"{ANDROID}pathData"),
        )
        self.assertEqual(monochrome_paths[0].get(f"{ANDROID}strokeColor"), "#FFFFFF")
        self.assertEqual(
            monochrome_paths[1].get(f"{ANDROID}pathData"),
            foreground_paths[1].get(f"{ANDROID}pathData"),
        )
        self.assertEqual(monochrome_paths[1].get(f"{ANDROID}fillColor"), "#FFFFFF")
        colors = ET.parse(
            ROOT / "mobile/android/app/src/main/res/values/colors.xml"
        ).getroot()
        self.assertEqual(
            colors.find("color[@name='lifeos_launcher_background']").text,
            "#26282A",
        )

    def test_legacy_launcher_icon_keeps_a_complete_vector_fallback(self):
        icon = ET.parse(ROOT / "mobile/android/app/src/main/res/mipmap/ic_lifeos.xml").getroot()
        paths = icon.findall("path")

        self.assertEqual(icon.tag, "vector")
        self.assertEqual(icon.get(f"{ANDROID}viewportWidth"), "108")
        self.assertEqual(len(paths), 3)
        self.assertEqual(paths[0].get(f"{ANDROID}fillColor"), "#26282A")
        self.assertEqual(paths[1].get(f"{ANDROID}strokeColor"), "#F7F4EB")
        self.assertEqual(paths[1].get(f"{ANDROID}strokeWidth"), "12")
        self.assertEqual(paths[1].get(f"{ANDROID}strokeLineCap"), "round")
        self.assertEqual(paths[1].get(f"{ANDROID}strokeLineJoin"), "round")
        self.assertEqual(paths[2].get(f"{ANDROID}fillColor"), "#83B5A6")


class AndroidWindowInsetsTests(unittest.TestCase):
    def test_native_container_consumes_insets_after_applying_padding(self):
        activity = (
            ROOT / "mobile/android/app/src/main/java/app/lifeos/mobile/MainActivity.java"
        ).read_text(encoding="utf-8")

        self.assertIn("view.setPadding(padding.left, padding.top, padding.right, padding.bottom);", activity)
        self.assertIn("return WindowInsets.CONSUMED;", activity)


if __name__ == "__main__":
    unittest.main()
