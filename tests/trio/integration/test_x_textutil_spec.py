"""Spec-driven integration tests for specs/discord-tools.md sections E1 and E2."""

import pytest

from src.discord_tools.textutil import extract_x_status_urls, oembed_text


# ---------------------------------------------------------------------------
# E1: extract_x_status_urls(text: str) -> list[str]
# ---------------------------------------------------------------------------


def test_e1_basic_x_com_url():
    text = "https://x.com/alice/status/1867543210987654321"
    assert extract_x_status_urls(text) == [
        "https://x.com/alice/status/1867543210987654321"
    ]


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com/alice/status/12345",
        "https://www.x.com/alice/status/12345",
        "https://mobile.x.com/alice/status/12345",
        "https://twitter.com/alice/status/12345",
        "https://www.twitter.com/alice/status/12345",
        "https://mobile.twitter.com/alice/status/12345",
    ],
)
def test_e1_supported_domains_and_prefixes_normalize_to_x_com(url):
    assert extract_x_status_urls(url) == ["https://x.com/alice/status/12345"]


def test_e1_extracts_from_surrounding_text():
    text = (
        "看這篇 https://x.com/trader_01/status/111111\n"
        "還有這篇 https://twitter.com/DevUser/status/222222 參考一下"
    )
    assert extract_x_status_urls(text) == [
        "https://x.com/trader_01/status/111111",
        "https://x.com/DevUser/status/222222",
    ]


def test_e1_normalizes_query_string():
    text = "分享貼文 https://x.com/alice/status/123456?s=20&t=AbC_123"
    assert extract_x_status_urls(text) == ["https://x.com/alice/status/123456"]


def test_e1_normalizes_fragment():
    text = "分享貼文 https://x.com/alice/status/123456#reply-1"
    assert extract_x_status_urls(text) == ["https://x.com/alice/status/123456"]


def test_e1_normalizes_query_and_fragment_together():
    text = "https://mobile.twitter.com/bob/status/987654?s=46&t=xyz#top"
    assert extract_x_status_urls(text) == ["https://x.com/bob/status/987654"]


def test_e1_preserves_order_of_appearance():
    text = (
        "first https://x.com/charlie/status/300 "
        "second https://twitter.com/alice/status/100 "
        "third https://mobile.x.com/bob/status/200"
    )
    assert extract_x_status_urls(text) == [
        "https://x.com/charlie/status/300",
        "https://x.com/alice/status/100",
        "https://x.com/bob/status/200",
    ]


def test_e1_deduplicates_exact_duplicates():
    text = (
        "https://x.com/alice/status/111 "
        "https://x.com/bob/status/222 "
        "https://x.com/alice/status/111"
    )
    assert extract_x_status_urls(text) == [
        "https://x.com/alice/status/111",
        "https://x.com/bob/status/222",
    ]


def test_e1_deduplicates_after_normalization_preserving_first_order():
    text = (
        "https://twitter.com/alice/status/111?s=20 "
        "https://x.com/bob/status/222 "
        "https://mobile.x.com/alice/status/111#frag "
        "https://www.twitter.com/alice/status/111"
    )
    assert extract_x_status_urls(text) == [
        "https://x.com/alice/status/111",
        "https://x.com/bob/status/222",
    ]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "這裡沒有任何連結，只有純文字 12345",
        "https://x.com/alice",
        "https://twitter.com/alice/likes",
    ],
)
def test_e1_returns_empty_list_when_no_valid_status_url(text):
    assert extract_x_status_urls(text) == []


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com/alice/status/abc",
        "https://x.com/alice/status/123abc",
        "https://x.com/alice/status/abc123",
        "https://twitter.com/alice/status/123_456",
        "https://x.com/alice/status/",
    ],
)
def test_e1_rejects_non_numeric_status_id(url):
    assert extract_x_status_urls(url) == []


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/alice/status/12345",
        "https://notx.com/alice/status/12345",
        "https://fxtwitter.com/alice/status/12345",
        "https://vxtwitter.com/alice/status/12345",
        "https://x.com.evil.com/alice/status/12345",
        "https://evil-twitter.com/alice/status/12345",
        "https://api.x.com/alice/status/12345",
        "https://sub.twitter.com/alice/status/12345",
    ],
)
def test_e1_rejects_other_domains(url):
    assert extract_x_status_urls(url) == []


def test_e1_mixed_valid_and_invalid_urls():
    text = (
        "bad domain https://fxtwitter.com/alice/status/111 "
        "bad id https://x.com/alice/status/222abc "
        "good 1 https://twitter.com/alice/status/333?s=20 "
        "profile https://x.com/bob "
        "good 2 https://mobile.x.com/bob/status/444#end"
    )
    assert extract_x_status_urls(text) == [
        "https://x.com/alice/status/333",
        "https://x.com/bob/status/444",
    ]


# ---------------------------------------------------------------------------
# E2: oembed_text(html_fragment: str) -> str
# ---------------------------------------------------------------------------


def test_e2_strips_html_tags_with_space_replacement():
    assert oembed_text("<p>Hello</p><p>World</p>") == "Hello World"
    assert oembed_text("Line1<br>Line2<br/>Line3") == "Line1 Line2 Line3"


def test_e2_strips_tags_with_attributes_and_multiline_tags():
    fragment = '<a\n  href="https://t.co/abc"\n  class="link">Click</a>'
    assert oembed_text(fragment) == "Click"


def test_e2_unescapes_html_entities():
    fragment = "<p>A &amp; B &mdash; &quot;hi&quot; &#39;ok&#x27;</p>"
    assert oembed_text(fragment) == 'A & B \u2014 "hi" \'ok\''


def test_e2_preserves_escaped_angle_brackets_after_tag_stripping():
    assert oembed_text("<p>1 &lt; 2 &amp; 3 &gt; 1</p>") == "1 < 2 & 3 > 1"
    assert oembed_text("<p>Use &lt;b&gt;tag&lt;/b&gt;</p>") == "Use <b>tag</b>"


def test_e2_collapses_whitespace_and_newlines():
    assert oembed_text("a   b\n\nc\r\n\td") == "a b c d"
    assert oembed_text("<div>\n  <p>  hello   \n\t  world  </p>\n</div>") == "hello world"


def test_e2_strips_leading_and_trailing_whitespace():
    assert oembed_text("   \t\n  hello world  \r\n  ") == "hello world"
    assert oembed_text("  <p>hello</p>  ") == "hello"


@pytest.mark.parametrize(
    "fragment",
    [
        "",
        "   \n\t\r\n  ",
        "<div><p><br/></p></div>",
    ],
)
def test_e2_empty_and_tags_only_input(fragment):
    assert oembed_text(fragment) == ""


def test_e2_realistic_twitter_oembed_fragment():
    fragment = (
        '<blockquote class="twitter-tweet">'
        '<p lang="zh" dir="ltr">今日筆記：回測完成<br>詳見 '
        '<a href="https://t.co/example">https://t.co/example</a></p>'
        "&mdash; Trader (@trader_bot) "
        '<a href="https://twitter.com/trader_bot/status/1867543210987654321">December 13, 2026</a>'
        "</blockquote>"
    )
    assert oembed_text(fragment) == (
        "今日筆記：回測完成 詳見 https://t.co/example "
        "\u2014 Trader (@trader_bot) December 13, 2026"
    )


def test_e2_plain_text_without_tags():
    assert oembed_text("  hello &amp;   world\nagain  ") == "hello & world again"
