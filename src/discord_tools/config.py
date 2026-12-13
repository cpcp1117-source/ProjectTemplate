"""Project settings and runtime credentials."""

import os
from pathlib import Path
import tomllib

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_config(path: Path | None = None) -> dict:
    with (path if path is not None else PROJECT_ROOT / "config" / "discord.toml").open("rb") as stream:
        return tomllib.load(stream)


def load_secrets(path: Path | None = None) -> dict[str, str]:
    path = path if path is not None else PROJECT_ROOT / ".env"
    secrets = {}
    try:
        contents = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        contents = ""
    for line in contents.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, separator, value = line.partition("=")
        if not separator:
            continue
        name = name.strip().removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        secrets[name] = value
    # Windows 會把環境變數名稱轉成大寫，因此以不分大小寫的方式合併，環境變數優先。
    existing = {name.upper(): name for name in secrets}
    for name, value in os.environ.items():
        secrets[existing.get(name.upper(), name)] = value
    return {
        name: value for name, value in secrets.items()
        if any(marker in name.upper() for marker in ("TOKEN", "SECRET", "KEY"))
    }


def get_token(bot: str, secrets: dict[str, str] | None = None) -> str:
    name = f"DISCORD_{bot}_BOT_TOKEN"
    values = load_secrets() if secrets is None else secrets
    token = values.get(name)
    if not token:  # Windows 環境變數名稱為大寫，退而不分大小寫比對
        token = next((v for k, v in values.items() if k.upper() == name.upper()), "")
    if not token:
        raise ValueError(f"Missing environment variable {name}")
    return token
