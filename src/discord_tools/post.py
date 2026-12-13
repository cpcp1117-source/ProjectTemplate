"""Post checked text and optional attachments to a configured Discord target."""

import argparse
import json
from mimetypes import guess_type
from pathlib import Path
import sys
from uuid import uuid4

from .config import get_token, load_config, load_secrets
from .http import DiscordHTTPError, request_json
from .textutil import find_secrets, redact, split_message


def _target_id(config: dict, target: str) -> str:
    if target in ("progress", "results"):
        return config["channels"][target]
    if target.startswith("thread:"):
        key = target.removeprefix("thread:")
        if key in config["threads"]:
            return config["threads"][key]
    raise ValueError(f"Unknown target: {target}")


def _post_body(content: str, attachments: list[tuple[Path, bytes]]) -> tuple[bytes, str]:
    payload = {"content": content}
    if not attachments:
        return json.dumps(payload).encode("utf-8"), "application/json"

    boundary = uuid4().hex
    parts = []
    payload["attachments"] = [
        {"id": index, "filename": path.name}
        for index, (path, _) in enumerate(attachments)
    ]
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="payload_json"\r\n'
        "Content-Type: application/json\r\n\r\n".encode("utf-8")
        + json.dumps(payload).encode("utf-8") + b"\r\n"
    )
    for index, (path, content_bytes) in enumerate(attachments):
        filename = path.name.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "_").replace("\n", "_")
        media_type = guess_type(path.name)[0] or "application/octet-stream"
        header = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="files[{index}]"; filename="{filename}"\r\n'
            f"Content-Type: {media_type}\r\n\r\n"
        )
        parts.extend((header.encode("utf-8"), content_bytes, b"\r\n"))
    parts.append(f"--{boundary}--\r\n".encode("ascii"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot", choices=("Kearsarge", "Shinano", "Essex"), required=True)
    parser.add_argument("--target", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path)
    source.add_argument("--text")
    parser.add_argument("--attach", type=Path, action="append", default=[])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    token = ""
    try:
        secrets = load_secrets()
        token_name = f"DISCORD_{args.bot}_BOT_TOKEN"
        token = secrets.get(token_name, "")
        content = args.file.read_text(encoding="utf-8") if args.file else args.text
        matches = find_secrets(content, secrets)
        if token and len(token) < 8 and token in content:
            matches.insert(0, f"known:{token_name}")
        if matches:
            print("\n".join(matches), file=sys.stderr)
            return 1
        channel = _target_id(load_config(), args.target)
        parts = split_message(content)
        if not parts and not args.attach:
            raise ValueError("No text or attachments to send")
        if not parts:
            parts = [""]
        if args.dry_run:
            print(f"Target: {args.target} ({channel})")
            for part in parts:
                print(part)
            return 0

        token = get_token(args.bot, secrets)
        attachments = [(path, path.read_bytes()) for path in args.attach]
        last_body, last_type = _post_body(parts[-1], attachments)
        for index, part in enumerate(parts):
            body, content_type = (last_body, last_type) if index == len(parts) - 1 else _post_body(part, [])
            result = request_json(
                f"/channels/{channel}/messages", token, method="POST",
                body=body, content_type=content_type,
            )
            print(redact(str(result["id"]), token))
    except (DiscordHTTPError, OSError, ValueError, KeyError) as error:
        print(redact(str(error), token), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
