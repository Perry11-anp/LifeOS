import hashlib
import os
import subprocess
import sys
import unittest
import winreg
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from uuid import uuid4

from playwright.sync_api import expect

from windows_release import ROOT, add_home_action, available_port, navigate, release_page


SETUP_NAME = "LifeOS-Windows-x64-Setup.exe"
SILENT_OPTIONS = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")
UNINSTALL_KEYS = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
USER_SHELL_FOLDERS = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"


def run_setup(executable, log, *arguments):
    result = subprocess.run(
        [str(executable), *SILENT_OPTIONS, f"/LOG={log}", *arguments],
        timeout=120,
    )
    if result.returncode:
        details = log.read_bytes().decode("utf-8-sig", errors="replace") if log.exists() else ""
        raise AssertionError(f"{executable.name} exited with {result.returncode}\n{details}")


class WindowsInstallerTest(unittest.TestCase):
    def test_install_reinstall_and_uninstall_preserve_user_data(self):
        installer_id = f"LifeOS.SetupTest.{uuid4()}"
        key_path = f"{UNINSTALL_KEYS}\\{installer_id}_is1"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, USER_SHELL_FOLDERS) as key:
            programs = Path(os.path.expandvars(winreg.QueryValueEx(key, "Programs")[0]))

        with TemporaryDirectory(prefix="lifeos-installer-") as directory:
            root = Path(directory).resolve()
            install_dir = root / "LifeOS Desktop"
            app = install_dir / "LifeOS.exe"
            uninstall = install_dir / "unins000.exe"
            shortcut = programs / installer_id / "LifeOS.lnk"
            local_appdata = root / "Local AppData"
            database = local_appdata / "LifeOS" / "lifeos.sqlite3"
            env = {**os.environ, "LOCALAPPDATA": str(local_appdata)}
            port = available_port()

            subprocess.run([
                COMPILER, f"/DInstallerId={installer_id}", f"/DInstallerGroup={installer_id}",
                f"/DAppVersion={VERSION}", f"/DPayloadDir={PAYLOAD}", f"/O{root}", SCRIPT,
            ], check=True, timeout=180)
            setup = root / SETUP_NAME
            install_argument = f"/DIR={install_dir}"

            try:
                run_setup(setup, root / "install.log", install_argument)
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                    self.assertEqual(winreg.QueryValueEx(key, "DisplayName")[0], "LifeOS")
                    self.assertEqual(winreg.QueryValueEx(key, "DisplayVersion")[0], VERSION)
                self.assertTrue(shortcut.is_file(), shortcut)

                guide = install_dir / "USER_GUIDE.txt"
                self.assertEqual(guide.read_bytes(), (ROOT / guide.name).read_bytes())
                with release_page(None, port, executable=app, env=env) as (page, origin):
                    health = page.request.get(f"{origin}/api/health").json()
                    self.assertEqual(Path(health["dataDirectory"]), database.parent)
                    self.assertEqual(health["windowsVersion"], VERSION)
                    add_home_action(page, "安装后保存的事项")
                    navigate(page, "数据与设置")
                    update = page.get_by_role("region", name="应用更新", exact=True)
                    expect(update.get_by_role("button", name="检查更新", exact=True)).to_be_enabled()
                    expect(update.get_by_text(VERSION, exact=True)).to_be_visible()

                guide.write_text("Old installed guide", encoding="utf-8")
                run_setup(setup, root / "reinstall.log", install_argument)
                self.assertEqual(guide.read_bytes(), (ROOT / guide.name).read_bytes())
                with release_page(None, port, executable=app, env=env) as (page, _):
                    expect(page.get_by_role("checkbox", name="为「安装后保存的事项」标记完成")).to_be_visible()

                with database.open("rb") as file:
                    checksum = hashlib.file_digest(file, "sha256").hexdigest()
            finally:
                if uninstall.is_file():
                    subprocess.run([str(uninstall), *SILENT_OPTIONS], check=True, timeout=120)
                    # Inno Setup finishes removing the installation in a detached process.
                    deadline = monotonic() + 15
                    while install_dir.exists() and monotonic() < deadline:
                        sleep(0.1)

            self.assertFalse(install_dir.exists())
            self.assertFalse(shortcut.exists())
            with self.assertRaises(FileNotFoundError):
                winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path).Close()
            with database.open("rb") as file:
                self.assertEqual(hashlib.file_digest(file, "sha256").hexdigest(), checksum)


if __name__ == "__main__":
    COMPILER, SCRIPT, PAYLOAD, VERSION = sys.argv[1:]
    unittest.main(argv=[sys.argv[0]], verbosity=2)
