import os
from pathlib import Path
import re
import signal
import subprocess
from threading import Thread

from backend.server import LOOPBACK, create_server


ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "frontend" / "dist"


def setting(name: str, railway_name: str) -> str:
    value = os.environ.get(name) or os.environ.get(railway_name)
    if not value:
        raise ValueError(f"请设置 {name} 或 {railway_name}。")
    return value


def serve() -> int:
    domain = setting("LIFEOS_PUBLIC_DOMAIN", "RAILWAY_PUBLIC_DOMAIN")
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", domain):
        raise ValueError("请提供小写域名，例如 lifeos.example.com。")

    password_hash = os.environ.get("LIFEOS_PASSWORD_HASH", "")
    if not re.fullmatch(r"\$2[aby]\$\d{2}\$[./a-zA-Z0-9]{53}", password_hash, flags=re.ASCII):
        raise ValueError("请设置由 caddy hash-password 生成的 LIFEOS_PASSWORD_HASH。")

    port = int(os.environ.get("PORT", "8080"))
    if not 1 <= port <= 65535:
        raise ValueError("PORT 必须介于 1 和 65535 之间。")
    bind_address = os.environ.get("LIFEOS_BIND_ADDRESS", "0.0.0.0")
    if bind_address not in ("0.0.0.0", LOOPBACK):
        raise ValueError("LIFEOS_BIND_ADDRESS 必须是 0.0.0.0 或 127.0.0.1。")

    data_dir = Path(setting("LIFEOS_DATA_DIR", "RAILWAY_VOLUME_MOUNT_PATH"))
    if not data_dir.is_absolute() or not data_dir.is_dir():
        raise ValueError("请将数据路径设为已挂载的持久目录。")
    if not (STATIC / "index.html").is_file():
        raise ValueError("找不到 LifeOS 页面，请先构建前端。")

    with create_server(LOOPBACK, 0, data_dir=data_dir, static_dir=STATIC,
                       public_origin=f"https://{domain}") as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            env = {**os.environ, "LIFEOS_DOMAIN": domain, "LIFEOS_UPSTREAM": server.authority,
                   "LIFEOS_BIND_ADDRESS": bind_address, "PORT": str(port)}
            with subprocess.Popen(
                ["caddy", "run", "--config", str(ROOT / "deploy" / "Caddyfile"), "--adapter", "caddyfile"],
                env=env,
            ) as gateway:
                def stop_gateway(_signum, _frame):
                    gateway.terminate()

                signal.signal(signal.SIGTERM, stop_gateway)
                return gateway.wait()
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    try:
        raise SystemExit(serve())
    except (OSError, ValueError) as error:
        raise SystemExit(f"无法启动 LifeOS 网页版。{error}") from None
