import ast
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "frontend" / "src"
TOKENS = SOURCE / "styles" / "tokens.css"
RAW_COLOUR = re.compile(r"#(?:[0-9a-fA-F]{3,4}){1,2}\b|\b(?:rgb|hsl|oklch|oklab)a?\(")

# What the server only says to whoever runs it: wrong configuration, and release information that a request answers with
# its own message.
OPERATOR_MESSAGES = {
    "backend/server.py": ["LifeOS 只能监听 127.0.0.1。"],
    "backend/windows_updates.py": [
        "Windows 更新版本或发布仓库配置无效。", "Windows 更新站点必须是 HTTPS 来源。", "Windows 更新信息过大。",
        "Windows 更新信息无效。", "Windows 更新版本无效。",
    ],
    "cloud/android_updates.py": [
        "没有可用的正式 Android 更新。", "最新 Android 版本没有可下载的安装包。", "Android 安装包信息无效。",
        "无法准备 Android 安装包下载。", "GitHub 未返回安全的安装包下载地址。", "Android 安装包下载地址无效。",
    ],
    "cloud/auth.py": [
        "Supabase URL 必须是 HTTPS 项目地址。", "会话密钥必须至少有 32 字节。",
        "设备授权码哈希必须是 64 位十六进制字符串。", "请提供 Supabase publishable key。",
    ],
    "cloud/github_releases.py": [
        "GitHub 发布仓库必须是 owner/repository。", "GitHub 发布令牌不能为空。", "发布信息格式无效。",
        "发布信息过大。", "无法读取发布信息。",
    ],
    "cloud/store.py": ["云端数据库必须通过 TLS 连接。", "读取资料时不能保存更改。", "无法锁定云端资料。"],
    "cloud/windows_updates.py": ["Windows 发布信息无效。"],
}


def sources(*suffixes):
    return sorted(path for path in SOURCE.rglob("*") if path.suffix in suffixes)


def server_messages(path):
    """Every Chinese sentence in a module of the server, with 0 for the parts that are filled in."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    parts = {id(part) for node in ast.walk(tree) if isinstance(node, ast.JoinedStr) for part in node.values}
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            text = "".join(part.value if isinstance(part, ast.Constant) else "0" for part in node.values)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in parts:
            text = node.value
        else:
            continue
        if re.search(r"[\u4e00-\u9fff]", text) and text.endswith("。"):
            yield text


class FrontendSourceTests(unittest.TestCase):
    def test_colours_come_from_the_tokens(self):
        for path in sources(".vue", ".ts", ".css"):
            if path == TOKENS:
                continue
            text = path.read_text(encoding="utf-8")
            if path.name == "theme.ts":  # The colour of the browser's own bar can't be a variable: it repeats --background.
                for colour in RAW_COLOUR.findall(text):
                    self.assertIn(f"--background: {colour};", TOKENS.read_text(encoding="utf-8"))
                continue
            with self.subTest(path=path.relative_to(SOURCE)):
                self.assertEqual(RAW_COLOUR.findall(text), [])

    def test_sizes_in_templates_are_multiples_of_6px(self):
        for path in sources(".vue"):
            template = path.read_text(encoding="utf-8").partition("<template>")[2]
            values = [int(value) for value in re.findall(r"(?<![\d.])(\d+)px", re.sub(r"<!--.*?-->", "", template, flags=re.S))]
            with self.subTest(path=path.relative_to(SOURCE)):
                self.assertEqual([value for value in values if value > 1 and value % 6], [])

    def test_only_the_component_library_uses_its_foundations(self):
        library = SOURCE / "components" / "ui"
        for path in sources(".vue", ".ts"):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.relative_to(SOURCE)):
                if not path.is_relative_to(library) and path.name != "App.vue":  # App.vue sets up its providers.
                    self.assertEqual(text.count("reka-ui"), 0)
                if path != library / "icon" / "icons.ts":
                    self.assertEqual(text.count("kubai-icons-vue"), 0)
                if not path.is_relative_to(library):
                    self.assertEqual(re.findall(r"<(?:select|textarea|dialog)\b", text), [])

    def test_every_message_of_the_server_has_an_english_version(self):
        translations = (SOURCE / "locales" / "en" / "server.ts").read_text(encoding="utf-8")
        known = set(re.findall(r"^  '([^']+。)':", translations, flags=re.M))
        patterns = [re.compile(pattern) for pattern in re.findall(r"^  \[/(.+)/,", translations, flags=re.M)]
        said = set()
        for path in sorted([*(ROOT / "backend").glob("*.py"), *(ROOT / "cloud").glob("*.py")]):
            name = path.relative_to(ROOT).as_posix()
            for message in server_messages(path):
                said.add(message)
                if message in OPERATOR_MESSAGES.get(name, []):
                    continue
                with self.subTest(module=name, message=message):
                    self.assertTrue(message in known or any(pattern.search(message) for pattern in patterns))
        self.assertEqual(sorted(known - said), [], "Messages the server no longer sends")


if __name__ == "__main__":
    unittest.main()
