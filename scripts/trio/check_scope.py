#!/usr/bin/env python3
"""檢查工作樹中被改動的檔案是否都在任務單的 allow 範圍內且不在 deny 內。

用法: python scripts/trio/check_scope.py tasks/T001.md [--base HEAD] [--repo .]
退出碼: 0 = 未越界, 1 = 有越界, 2 = 任務單格式錯誤
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path


def parse_front_matter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        raise ValueError("任務單缺少 front matter (--- ... ---)")
    data, key = {}, None
    for raw in m.group(1).splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        item = re.match(r"^\s*-\s+(.+)$", line)
        if item and key:
            data[key].append(item.group(1).strip())
            continue
        kv = re.match(r"^(\w+):\s*(.*)$", line)
        if kv:
            key, val = kv.group(1), kv.group(2).strip()
            data[key] = [] if val == "" else val
    return data


def glob_to_re(pattern):
    pattern = pattern.replace("\\", "/")
    out, i = "", 0
    while i < len(pattern):
        c = pattern[i]
        if pattern[i:i + 3] == "**/":
            out += "(?:.*/)?"
            i += 3
        elif pattern[i:i + 2] == "**":
            out += ".*"
            i += 2
        elif c == "*":
            out += "[^/]*"
            i += 1
        elif c == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(c)
            i += 1
    return re.compile("^" + out + "$")


def changed_files(repo):
    def git(*args):
        r = subprocess.run(["git", "-C", repo, "-c", "core.quotepath=false", *args], capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip())
        return r.stdout.splitlines()

    files = set(git("diff", "--name-only", "HEAD")) if has_head(repo) else set(git("diff", "--name-only"))
    files |= set(git("ls-files", "--others", "--exclude-standard"))
    return sorted(f.replace("\\", "/") for f in files if f)


def has_head(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "HEAD"],
                          capture_output=True).returncode == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--ignore", action="append", default=[],
                    help="額外忽略的路徑 glob（例如事前已存在的未追蹤檔）")
    args = ap.parse_args()

    try:
        fm = parse_front_matter(Path(args.task).read_text(encoding="utf-8"))
        allow = [glob_to_re(p) for p in fm.get("allow", [])]
        deny = [glob_to_re(p) for p in fm.get("deny", [])]
        if not allow:
            raise ValueError("任務單未定義 allow")
    except (OSError, ValueError) as e:
        print(f"[錯誤] {e}")
        return 2

    ignore = [glob_to_re(p) for p in args.ignore]
    violations = []
    files = changed_files(args.repo)
    for f in files:
        if any(r.match(f) for r in ignore):
            continue
        if any(r.match(f) for r in deny):
            violations.append((f, "命中 deny"))
        elif not any(r.match(f) for r in allow):
            violations.append((f, "不在 allow 內"))

    print(f"任務 {fm.get('id', '?')} / agent={fm.get('agent', '?')} / 異動檔案 {len(files)} 個")
    if violations:
        print("越界檔案:")
        for f, why in violations:
            print(f"  [X] {f}  ({why})")
        return 1
    print("[OK] 未越界")
    return 0


if __name__ == "__main__":
    sys.exit(main())
