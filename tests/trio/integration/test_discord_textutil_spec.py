"""Spec-based integration tests for src.discord_tools.textutil (Section A: A1-A4).

Derived strictly from specs/discord-tools.md without reading src/ implementation.
Uses only synthetic offline data; never reads .env or accesses the network.
"""

from __future__ import annotations

import re

import pytest

from src.discord_tools.textutil import (
    find_secrets,
    message_to_markdown,
    slugify,
    split_message,
)


# ---------------------------------------------------------------------------
# A1. split_message(text: str, limit: int = 2000) -> list[str]
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("raw", ["", " ", "   ", "\n\n", " \t\r\n  "])
def test_a1_empty_and_whitespace_only_returns_empty_list(raw: str) -> None:
    assert split_message(raw) == []
    assert split_message(raw, limit=10) == []


def test_a1_short_text_returns_single_trimmed_chunk() -> None:
    assert split_message("hello") == ["hello"]
    assert split_message("  hello world  \n", limit=50) == ["hello world"]
    assert split_message("x" * 20, limit=20) == ["x" * 20]
    assert split_message("a" * 2000) == ["a" * 2000]


def test_a1_each_chunk_within_limit_default_and_custom() -> None:
    long_text = (
        ("Paragraph line one.\n" * 60)
        + "\n"
        + ("word " * 500)
        + "\n\n"
        + ("z" * 2500)
    )
    chunks_default = split_message(long_text)
    assert len(chunks_default) >= 4
    assert all(isinstance(c, str) and 0 < len(c) <= 2000 for c in chunks_default)

    custom_text = "para one\nline two\n\npara two has several words\n\n" + ("q" * 35)
    chunks_custom = split_message(custom_text, limit=15)
    assert len(chunks_custom) >= 4
    assert all(isinstance(c, str) and 0 < len(c) <= 15 for c in chunks_custom)


def test_a1_no_empty_chunks_with_excess_blank_lines() -> None:
    text = "alpha1\n\n\n\nbeta22\n\n   \n\ngamma3"
    chunks = split_message(text, limit=10)
    assert len(chunks) >= 3
    assert all(c != "" for c in chunks)
    assert all(len(c) <= 10 for c in chunks)


def test_a1_priority_blank_line_over_newline_and_space() -> None:
    text = "aaaa\nbbbb\n\ncccc\ndddd"
    assert split_message(text, limit=16) == ["aaaa\nbbbb", "cccc\ndddd"]

    text_with_spaces = "aa bb\ncc dd\n\nee ff\ngg hh"
    assert split_message(text_with_spaces, limit=18) == [
        "aa bb\ncc dd",
        "ee ff\ngg hh",
    ]


def test_a1_priority_newline_over_space() -> None:
    text = "word1 word2\nword3 word4"
    assert split_message(text, limit=18) == ["word1 word2", "word3 word4"]


def test_a1_priority_space_over_hard_cut() -> None:
    text = "alpha bravo charlie"
    assert split_message(text, limit=14) == ["alpha bravo", "charlie"]


def test_a1_hard_cut_when_no_delimiter_available() -> None:
    text = "abcdefghij"
    chunks = split_message(text, limit=4)
    assert chunks == ["abcd", "efgh", "ij"]
    assert all(0 < len(c) <= 4 for c in chunks)


def test_a1_no_content_lost() -> None:
    text = (
        "第一段文字\n第二行內容 with English\n\n"
        "Another paragraph with multiple words to test splitting\n"
        + ("K" * 45)
        + "\n\n結尾段落!"
    )
    chunks = split_message(text, limit=20)
    assert chunks
    assert all(0 < len(c) <= 20 for c in chunks)
    expected_compact = re.sub(r"\s+", "", text)
    actual_compact = "".join(re.sub(r"\s+", "", c) for c in chunks)
    assert actual_compact == expected_compact


def test_a1_no_content_lost_default_limit() -> None:
    text = "\n\n".join(
        [
            "段落" + ("測" * 400),
            " ".join(f"tok{i}" for i in range(400)),
            "X" * 2100,
        ]
    )
    chunks = split_message(text)
    assert len(chunks) >= 3
    assert all(0 < len(c) <= 2000 for c in chunks)
    assert "".join(re.sub(r"\s+", "", c) for c in chunks) == re.sub(r"\s+", "", text)


# ---------------------------------------------------------------------------
# A2. slugify(name: str) -> str
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("AI交易知識", "ai交易知識"),
        ("Hello World!", "hello-world"),
        ("a/b:c", "a-b-c"),
        ("???", "untitled"),
    ],
)
def test_a2_spec_examples(raw: str, expected: str) -> None:
    assert slugify(raw) == expected


def test_a2_lowercase_and_alnum_cjk_preserved() -> None:
    assert slugify("TradingBot2026策略回測") == "tradingbot2026策略回測"
    assert slugify("UPPERCASE123") == "uppercase123"


def test_a2_other_chars_replaced_and_consecutive_hyphens_collapsed() -> None:
    assert slugify("foo_bar") == "foo-bar"
    assert slugify("a   b\tc\nd") == "a-b-c-d"
    assert slugify("hello---world...2026") == "hello-world-2026"
    assert slugify("AI / 交易：策略 (v2)!") == "ai-交易-策略-v2"


def test_a2_strip_leading_and_trailing_hyphens() -> None:
    assert slugify("---hello---") == "hello"
    assert slugify("  !!!Hello World!!!  ") == "hello-world"


@pytest.mark.parametrize("raw", ["", "   ", "---", "!@#$%^&*()", "???"])
def test_a2_empty_result_returns_untitled(raw: str) -> None:
    assert slugify(raw) == "untitled"


# ---------------------------------------------------------------------------
# A3. message_to_markdown(msg: dict) -> str
# ---------------------------------------------------------------------------


def test_a3_full_message_format() -> None:
    msg = {
        "author": {"username": "alice"},
        "timestamp": "2026-04-01T12:34:56.000000+00:00",
        "content": "Hello Discord",
        "attachments": [
            {"filename": "chart.png", "url": "https://cdn.example.com/chart.png"}
        ],
        "embeds": [
            {"title": "Daily Note", "url": "https://example.com/note"}
        ],
    }
    expected = "\n".join(
        [
            "### alice · 2026-04-01T12:34:56.000000+00:00",
            "Hello Discord",
            "- 附件: chart.png https://cdn.example.com/chart.png",
            "- 嵌入: Daily Note https://example.com/note",
        ]
    )
    assert message_to_markdown(msg) == expected


def test_a3_header_preserves_timestamp_verbatim() -> None:
    ts = "2026-01-02T03:04:05.678901+00:00"
    msg = {"author": {"username": "bob"}, "timestamp": ts, "content": "ping"}
    out = message_to_markdown(msg)
    assert out.splitlines()[0] == f"### bob · {ts}"


def test_a3_empty_content_omitted() -> None:
    msg_only_header = {
        "author": {"username": "alice"},
        "timestamp": "2026-04-01T12:00:00+00:00",
        "content": "",
        "attachments": [],
        "embeds": [],
    }
    assert message_to_markdown(msg_only_header) == "### alice · 2026-04-01T12:00:00+00:00"

    msg_no_content_key = {
        "author": {"username": "alice"},
        "timestamp": "2026-04-01T12:00:00+00:00",
        "attachments": [
            {"filename": "report.pdf", "url": "https://cdn.example.com/report.pdf"}
        ],
    }
    expected = "\n".join(
        [
            "### alice · 2026-04-01T12:00:00+00:00",
            "- 附件: report.pdf https://cdn.example.com/report.pdf",
        ]
    )
    assert message_to_markdown(msg_no_content_key) == expected


def test_a3_multiline_content_preserved() -> None:
    msg = {
        "author": {"username": "alice"},
        "timestamp": "2026-04-01T12:00:00+00:00",
        "content": "第一行\n\n第二行\n  縮排行",
    }
    expected = "### alice · 2026-04-01T12:00:00+00:00\n第一行\n\n第二行\n  縮排行"
    assert message_to_markdown(msg) == expected


def test_a3_multiple_attachments() -> None:
    msg = {
        "author": {"username": "alice"},
        "timestamp": "2026-04-01T12:00:00+00:00",
        "content": "files",
        "attachments": [
            {"filename": "a.png", "url": "https://cdn.example.com/a.png"},
            {"filename": "b.csv", "url": "https://cdn.example.com/b.csv"},
        ],
    }
    expected = "\n".join(
        [
            "### alice · 2026-04-01T12:00:00+00:00",
            "files",
            "- 附件: a.png https://cdn.example.com/a.png",
            "- 附件: b.csv https://cdn.example.com/b.csv",
        ]
    )
    assert message_to_markdown(msg) == expected


def test_a3_embeds_full_partial_and_empty() -> None:
    msg = {
        "author": {"username": "alice"},
        "timestamp": "2026-04-01T12:00:00+00:00",
        "content": "",
        "embeds": [
            {"title": "Full", "url": "https://example.com/full"},
            {"title": "Title Only"},
            {"url": "https://example.com/only"},
            {},
            {"title": "", "url": ""},
            {"description": "no title and no url"},
        ],
    }
    expected = "\n".join(
        [
            "### alice · 2026-04-01T12:00:00+00:00",
            "- 嵌入: Full https://example.com/full",
            "- 嵌入: Title Only",
            "- 嵌入: https://example.com/only",
        ]
    )
    assert message_to_markdown(msg) == expected


@pytest.mark.parametrize(
    "msg",
    [
        {"timestamp": "2026-04-01T12:00:00+00:00", "content": "hi"},
        {"author": None, "timestamp": "2026-04-01T12:00:00+00:00", "content": "hi"},
        {"author": {}, "timestamp": "2026-04-01T12:00:00+00:00", "content": "hi"},
    ],
)
def test_a3_missing_author_uses_unknown(msg: dict) -> None:
    assert message_to_markdown(msg) == "### unknown · 2026-04-01T12:00:00+00:00\nhi"


def test_a3_no_trailing_blank_lines() -> None:
    samples = [
        {"author": {"username": "u"}, "timestamp": "2026-04-01T00:00:00Z", "content": ""},
        {"author": {"username": "u"}, "timestamp": "2026-04-01T00:00:00Z", "content": "ok"},
        {
            "author": {"username": "u"},
            "timestamp": "2026-04-01T00:00:00Z",
            "content": "",
            "embeds": [{}],
        },
    ]
    for msg in samples:
        out = message_to_markdown(msg)
        assert not out.endswith("\n")


# ---------------------------------------------------------------------------
# A4. find_secrets(text: str, secrets: dict[str, str]) -> list[str]
# ---------------------------------------------------------------------------


def test_a4_no_secrets_returns_empty_list() -> None:
    assert find_secrets("", {}) == []
    assert find_secrets("normal log line", {"API_SECRET": "fake-secret-99999"}) == []


def test_a4_known_secret_match_and_min_length_8() -> None:
    secret_8 = "abcd1234"
    secret_long = "fake-secret-token-value"
    secret_7 = "abc1234"

    secrets = {
        "LEN8": secret_8,
        "LONG_KEY": secret_long,
        "TOO_SHORT": secret_7,
        "EMPTY_VAL": "",
    }

    res_8 = find_secrets(f"leak={secret_8}", secrets)
    assert res_8 == ["known:LEN8"]
    assert all(secret_8 not in tag for tag in res_8)

    res_long = find_secrets(f"before {secret_long} after", secrets)
    assert res_long == ["known:LONG_KEY"]
    assert all(secret_long not in tag for tag in res_long)

    # Values shorter than 8 chars must not trigger a match.
    assert find_secrets(f"short={secret_7}", secrets) == []


@pytest.mark.parametrize(
    "fake_token",
    [
        "M" + ("a" * 23) + "." + ("b" * 6) + "." + ("c" * 27),
        "N" + ("a1_-" * 6) + "x." + "b2_-c3" + "." + ("d4_-" * 7),
        "O" + ("9" * 25) + "." + ("z" * 6) + "." + ("y" * 30),
    ],
)
def test_a4_discord_token_pattern_matches(fake_token: str) -> None:
    res = find_secrets(f"Authorization: Bot {fake_token}", {})
    assert res == ["pattern:discord-token"]
    assert all(fake_token not in tag for tag in res)


@pytest.mark.parametrize(
    "non_token",
    [
        "P" + ("a" * 23) + "." + ("b" * 6) + "." + ("c" * 27),  # invalid leading char
        "M" + ("a" * 22) + "." + ("b" * 6) + "." + ("c" * 27),  # part 1 too short
        "M" + ("a" * 23) + "." + ("b" * 5) + "." + ("c" * 27),  # part 2 len 5 != 6
        "M" + ("a" * 23) + "." + ("b" * 7) + "." + ("c" * 27),  # part 2 len 7 != 6
        "M" + ("a" * 23) + "." + ("b" * 6) + "." + ("c" * 26),  # part 3 too short
    ],
)
def test_a4_discord_token_pattern_rejects_non_matching(non_token: str) -> None:
    assert find_secrets(non_token, {}) == []


def test_a4_api_key_64_pattern_matches_and_boundaries() -> None:
    key64 = "aB34" * 16
    assert len(key64) == 64

    res_standalone = find_secrets(key64, {})
    assert res_standalone == ["pattern:api-key-64"]
    assert all(key64 not in tag for tag in res_standalone)

    res_delimited = find_secrets(f"key={key64};", {})
    assert res_delimited == ["pattern:api-key-64"]

    # Boundary: 63 alnum chars -> no match
    assert find_secrets("a" * 63, {}) == []
    # Boundary: 65 alnum chars -> no match (adjacent alnum excluded)
    assert find_secrets("a" * 65, {}) == []
    # Non-alnum char breaks continuity -> no match
    assert find_secrets(("a" * 32) + "_" + ("b" * 31), {}) == []


def test_a4_deduplicates_repeated_tags() -> None:
    secret_val = "fake-dup-secret-123"
    tok1 = "M" + ("a" * 23) + "." + ("b" * 6) + "." + ("c" * 27)
    tok2 = "N" + ("d" * 24) + "." + ("e" * 6) + "." + ("f" * 28)
    key1 = "A" * 64
    key2 = "B" * 64

    res_known = find_secrets(f"{secret_val} and again {secret_val}", {"DUP": secret_val})
    assert res_known == ["known:DUP"]

    res_tok = find_secrets(f"{tok1}\n{tok2}", {})
    assert res_tok == ["pattern:discord-token"]

    res_key = find_secrets(f"{key1} {key2}", {})
    assert res_key == ["pattern:api-key-64"]


def test_a4_multiple_hits_combined_never_leaks_secret_values() -> None:
    s1 = "fake-known-secret-one"
    s2 = "fake-known-secret-two"
    tok = "O" + ("x" * 23) + "." + ("y" * 6) + "." + ("z" * 27)
    key64 = "C1d2" * 16

    text = f"s1={s1}\ns2={s2}\ntok={tok}\nkey={key64}"
    res = find_secrets(text, {"S1": s1, "S2": s2})
    assert set(res) == {
        "known:S1",
        "known:S2",
        "pattern:discord-token",
        "pattern:api-key-64",
    }
    assert len(res) == 4
    for raw_secret in (s1, s2, tok, key64):
        assert all(raw_secret not in tag for tag in res)

    # Same value hitting both known:<name> and pattern:api-key-64
    res_overlap = find_secrets(f"leak {key64}", {"BINANCE_TEST": key64})
    assert set(res_overlap) == {"known:BINANCE_TEST", "pattern:api-key-64"}
    assert len(res_overlap) == 2
    assert all(key64 not in tag for tag in res_overlap)
