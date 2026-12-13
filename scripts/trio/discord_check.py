#!/usr/bin/env python3
"""唯讀檢查 Discord Bot 設定：身分、頻道／討論串可見性、歷史讀取、Message Content Intent。

不發送任何訊息，不印出 token。
用法: python scripts/discord_check.py --channel <ID> [--channel <ID> ...]
token 從專案根目錄 .env 的 DISCORD_<名稱>_BOT_TOKEN 讀取。
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://discord.com/api/v10"
CHANNEL_TYPES = {0: "文字頻道", 5: "公告頻道", 10: "公告討論串", 11: "公開討論串",
                 12: "私人討論串", 15: "論壇(Forum)", 16: "媒體頻道"}
FLAG_CONTENT = 1 << 18          # GATEWAY_MESSAGE_CONTENT
FLAG_CONTENT_LIMITED = 1 << 19  # GATEWAY_MESSAGE_CONTENT_LIMITED


def load_tokens(env_path):
    tokens = {}
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"^\s*DISCORD_(\w+?)_BOT_TOKEN\s*=\s*(.*)$", line)
        if m and m.group(2).strip().strip("\"'"):
            tokens[m.group(1)] = m.group(2).strip().strip("\"'")
    return tokens


def call(token, path):
    req = urllib.request.Request(
        API + path,
        headers={"Authorization": f"Bot {token}",
                 "User-Agent": "DiscordBot (local-check, 1.0)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read())
        except Exception:
            body = {}
        return e.code, body
    except Exception as e:  # 網路錯誤
        return 0, {"message": str(e)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", action="append", required=True)
    ap.add_argument("--env", default=str(Path(__file__).resolve().parents[2] / ".env"))
    args = ap.parse_args()

    tokens = load_tokens(Path(args.env))
    if not tokens:
        print("[錯誤] .env 找不到任何 DISCORD_<名稱>_BOT_TOKEN")
        return 2

    failed = False
    for name, token in tokens.items():
        print(f"\n=== {name} ===")
        st, me = call(token, "/users/@me")
        if st != 200:
            print(f"  [X] token 驗證失敗 (HTTP {st}): {me.get('message', '')}")
            failed = True
            continue
        print(f"  [OK] 身分: {me.get('username')} (bot={me.get('bot')})")

        st, app = call(token, "/applications/@me")
        if st == 200:
            flags = app.get("flags", 0)
            if flags & (FLAG_CONTENT | FLAG_CONTENT_LIMITED):
                print("  [OK] Message Content Intent: 已開啟")
            else:
                print("  [X] Message Content Intent: 未開啟（讀不到訊息內文）")
                failed = True

        for cid in args.channel:
            st, ch = call(token, f"/channels/{cid}")
            if st != 200:
                print(f"  [X] {cid}: 看不到 (HTTP {st}) {ch.get('message', '')}")
                failed = True
                continue
            kind = CHANNEL_TYPES.get(ch.get("type"), f"type={ch.get('type')}")
            print(f"  [OK] {cid}: 「{ch.get('name')}」 {kind}")
            if ch.get("type") == 15:  # 論壇本身沒有 messages，改查討論串清單不在此做
                print("       (論壇頻道：需另外取得其中的討論串才能讀訊息)")
                continue
            st, msgs = call(token, f"/channels/{cid}/messages?limit=1")
            if st == 200:
                print(f"       [OK] 可讀取歷史訊息 (取得 {len(msgs)} 則)")
            else:
                print(f"       [X] 無法讀取歷史訊息 (HTTP {st}) {msgs.get('message', '')}")
                failed = True
    print()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
