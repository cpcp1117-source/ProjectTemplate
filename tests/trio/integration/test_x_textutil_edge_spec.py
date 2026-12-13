"""Spec-driven edge-case tests for specs/discord-tools.md section E4."""

import pytest

from src.discord_tools.textutil import extract_x_status_urls, oembed_text


# ---------------------------------------------------------------------------
# E4 -> E1 補充: extract_x_status_urls(text: str) -> list[str]
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://x.com/alice/status/12345",
        "http://www.x.com/alice/status/12345",
        "http://mobile.x.com/alice/status/12345",
        "http://twitter.com/alice/status/12345",
        "http://www.twitter.com/alice/status/12345",
        "http://mobile.twitter.com/alice/status/12345",
    ],
)
def test_e4_http_scheme_accepted_and_normalized(url):
    assert extract_x_status_urls(url) == ["https://x.com/alice/status/12345"]


@pytest.mark.parametrize(
    "url",
    [
        "https://X.COM/alice/status/12345",
        "https://TWITTER.COM/alice/status/12345",
        "https://WWW.X.COM/alice/status/12345",
        "https://MOBILE.Twitter.Com/alice/status/12345",
        "http://Www.Twitter.COM/alice/status/12345",
        "http://Mobile.X.Com/alice/status/12345",
    ],
)
def test_e4_domain_and_prefix_case_insensitive(url):
    assert extract_x_status_urls(url) == ["https://x.com/alice/status/12345"]


@pytest.mark.parametrize(
    "text",
    [
        "ftp://x.com/alice/status/12345",
        "mailto:x.com/alice/status/12345",
        "x.com/alice/status/12345",
    ],
)
def test_e4_non_http_scheme_rejected(text):
    assert extract_x_status_urls(text) == []


def test_e4_username_preserves_original_case():
    text = (
        "https://TWITTER.COM/Alice_Bob01/status/11111 "
        "http://MOBILE.X.COM/Trader_XYZ_99/status/22222"
    )
    assert extract_x_status_urls(text) == [
        "https://x.com/Alice_Bob01/status/11111",
        "https://x.com/Trader_XYZ_99/status/22222",
    ]


@pytest.mark.parametrize(
    "username",
    [
        "a",
        "_",
        "9",
        "AbCdEfGhIj_1234",  # exactly 15 characters
        "1234567890",
        "___",
    ],
)
def test_e4_username_valid_length_and_charset_boundaries(username):
    url = f"https://x.com/{username}/status/54321"
    assert extract_x_status_urls(url) == [f"https://x.com/{username}/status/54321"]


@pytest.mark.parametrize(
    "username",
    [
        "AbCdEfGhIj_12345",  # 16 characters (> 15)
        "a" * 20,
    ],
)
def test_e4_username_exceeding_15_chars_rejected(username):
    url = f"https://x.com/{username}/status/54321"
    assert extract_x_status_urls(url) == []


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com//status/54321",
        "https://x.com/alice-bob/status/54321",
        "https://x.com/alice.bob/status/54321",
        "https://x.com/@alice/status/54321",
        "https://x.com/小明/status/54321",
        "https://x.com/alice bob/status/54321",
    ],
)
def test_e4_username_invalid_characters_rejected(url):
    assert extract_x_status_urls(url) == []


def test_e4_trailing_slash_ignored():
    text = "https://x.com/alice/status/123456/"
    assert extract_x_status_urls(text) == ["https://x.com/alice/status/123456"]


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com/alice/status/123456/photo/1",
        "https://x.com/alice/status/123456/photo/2?s=20#top",
        "http://mobile.twitter.com/alice/status/123456/photo/1",
    ],
)
def test_e4_photo_suffix_ignored(url):
    assert extract_x_status_urls(url) == ["https://x.com/alice/status/123456"]


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com/alice/status/123456/video/1",
        "https://x.com/alice/status/123456/analytics",
        "https://x.com/alice/status/123456/quotes",
        "https://x.com/alice/status/123456/retweets",
    ],
)
def test_e4_video_and_other_path_suffix_ignored(url):
    assert extract_x_status_urls(url) == ["https://x.com/alice/status/123456"]


@pytest.mark.parametrize(
    "text",
    [
        "看這篇 https://x.com/alice/status/123456, 很實用",
        "請參考 https://x.com/alice/status/123456.",
        "太強了 https://x.com/alice/status/123456!",
        "看過嗎 https://x.com/alice/status/123456?",
        "連結 https://x.com/alice/status/123456; 備註",
        "出處 https://x.com/alice/status/123456: 如上",
    ],
)
def test_e4_id_followed_by_ascii_punctuation_ignored(text):
    assert extract_x_status_urls(text) == ["https://x.com/alice/status/123456"]


@pytest.mark.parametrize(
    "text",
    [
        "https://x.com/alice/status/123456）",
        "https://x.com/alice/status/123456，下一句",
        "https://x.com/alice/status/123456。",
        "https://x.com/alice/status/123456！",
        "https://x.com/alice/status/123456？",
        "https://x.com/alice/status/123456、其他",
        "https://x.com/alice/status/123456】",
        "https://x.com/alice/status/123456」",
    ],
)
def test_e4_id_followed_by_fullwidth_punctuation_ignored(text):
    assert extract_x_status_urls(text) == ["https://x.com/alice/status/123456"]


@pytest.mark.parametrize(
    "text",
    [
        "https://x.com/alice/status/123456這篇寫得很好",
        "https://x.com/alice/status/123456中文說明",
        "https://twitter.com/alice/status/123456日本語テキスト",
    ],
)
def test_e4_id_followed_by_cjk_text_ignored(text):
    assert extract_x_status_urls(text) == ["https://x.com/alice/status/123456"]


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com/alice/status/123abc",
        "https://x.com/alice/status/123ABC",
        "https://x.com/alice/status/123a",
        "https://x.com/alice/status/123Z",
        "https://x.com/alice/status/123_456",
        "https://x.com/alice/status/123_",
        "https://x.com/alice/status/123abc/photo/1",
        "https://x.com/i/web/status/123abc",
        "https://x.com/i/status/123_xyz",
    ],
)
def test_e4_id_followed_by_ascii_letter_or_underscore_rejected(url):
    assert extract_x_status_urls(url) == []


def test_e4_invalid_id_skipped_while_valid_id_extracted():
    text = (
        "無效 https://x.com/alice/status/123abc "
        "有效 https://x.com/bob/status/456中文"
    )
    assert extract_x_status_urls(text) == ["https://x.com/bob/status/456"]


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com/i/web/status/123456789",
        "http://x.com/i/web/status/123456789",
        "https://twitter.com/i/web/status/123456789",
        "https://mobile.twitter.com/i/web/status/123456789?s=20",
        "https://WWW.X.COM/i/web/status/123456789/photo/1",
        "http://MOBILE.TWITTER.COM/i/web/status/123456789/",
    ],
)
def test_e4_i_web_status_normalized_to_i_status(url):
    assert extract_x_status_urls(url) == ["https://x.com/i/status/123456789"]


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com/i/status/123456789",
        "http://twitter.com/i/status/123456789",
        "https://MOBILE.X.COM/i/status/123456789#top",
        "https://www.twitter.com/i/status/123456789/video/1",
    ],
)
def test_e4_i_status_normalized(url):
    assert extract_x_status_urls(url) == ["https://x.com/i/status/123456789"]


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com/alice/web/status/123456789",
        "https://x.com/i/other/status/123456789",
    ],
)
def test_e4_non_i_web_status_rejected(url):
    assert extract_x_status_urls(url) == []


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com/alice/statuses/123456",
        "https://twitter.com/alice/statuses/123456",
        "http://mobile.twitter.com/alice/statuses/123456",
        "https://x.com/i/web/statuses/123456",
        "https://x.com/i/statuses/123456",
    ],
)
def test_e4_statuses_plural_rejected(url):
    assert extract_x_status_urls(url) == []


def test_e4_statuses_ignored_when_mixed_with_status():
    text = (
        "舊格式 https://twitter.com/alice/statuses/111 "
        "新格式 https://x.com/alice/status/222"
    )
    assert extract_x_status_urls(text) == ["https://x.com/alice/status/222"]


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "https://x.com/Alice/status/999 https://x.com/alice/status/999",
            ["https://x.com/Alice/status/999"],
        ),
        (
            "https://x.com/Alice/status/999 https://twitter.com/bob/status/999",
            ["https://x.com/Alice/status/999"],
        ),
        (
            "https://x.com/i/web/status/999 https://x.com/Alice/status/999",
            ["https://x.com/i/status/999"],
        ),
        (
            "https://x.com/Alice/status/999 https://x.com/i/web/status/999",
            ["https://x.com/Alice/status/999"],
        ),
    ],
)
def test_e4_dedup_by_id_keeps_first_username_and_case(text, expected):
    assert extract_x_status_urls(text) == expected


def test_e4_dedup_by_id_preserves_first_appearance_order():
    text = (
        "1) http://twitter.com/UserOne/status/200/photo/1\n"
        "2) https://x.com/UserTwo/status/100\n"
        "3) https://x.com/userone/status/200?s=20\n"
        "4) https://x.com/i/web/status/300\n"
        "5) https://mobile.x.com/other/status/100#top\n"
        "6) https://x.com/UserThree/status/300"
    )
    assert extract_x_status_urls(text) == [
        "https://x.com/UserOne/status/200",
        "https://x.com/UserTwo/status/100",
        "https://x.com/i/status/300",
    ]


@pytest.mark.parametrize(
    "text",
    [
        "<https://x.com/alice/status/98765>",
        "<https://x.com/alice/status/98765?s=20>",
        "(https://x.com/alice/status/98765)",
        "[貼文連結](https://x.com/alice/status/98765/photo/1)",
        "[https://x.com/alice/status/98765]",
        "（https://x.com/alice/status/98765）",
        "【https://x.com/alice/status/98765】",
        "「https://x.com/alice/status/98765」",
        "《https://x.com/alice/status/98765》",
        "（請見 https://x.com/alice/status/98765）。",
    ],
)
def test_e4_url_wrapped_in_brackets(text):
    assert extract_x_status_urls(text) == ["https://x.com/alice/status/98765"]


def test_e4_multiple_wrapped_and_punctuated_urls():
    text = (
        "參考 (<https://x.com/UserA/status/1>)、"
        "[https://twitter.com/UserB/status/2/photo/1]、"
        "（http://x.com/i/web/status/3）。"
        "還有 https://mobile.x.com/UserD/status/4！"
    )
    assert extract_x_status_urls(text) == [
        "https://x.com/UserA/status/1",
        "https://x.com/UserB/status/2",
        "https://x.com/i/status/3",
        "https://x.com/UserD/status/4",
    ]


# ---------------------------------------------------------------------------
# E4 -> E2 補充: oembed_text(html_fragment: str) -> str
# ---------------------------------------------------------------------------


def test_e4_oembed_removes_script_block_with_content():
    fragment = '<p>Hello</p><script>alert("xss");</script><p>World</p>'
    assert oembed_text(fragment) == "Hello World"


def test_e4_oembed_removes_script_with_attributes_multiline_and_angle_brackets():
    fragment = (
        '<blockquote class="twitter-tweet"><p>Before</p></blockquote>'
        '<script async src="https://platform.twitter.com/widgets.js" charset="utf-8"></script>'
        '<script type="text/javascript">\n'
        '  if (a < b && c > d) {\n'
        '    console.log("hidden");\n'
        '  }\n'
        '</script>'
        '<p>After</p>'
    )
    assert oembed_text(fragment) == "Before After"


def test_e4_oembed_removes_multiple_script_blocks_non_greedily():
    fragment = "<script>first()</script>Keep This<script>second()</script>"
    assert oembed_text(fragment) == "Keep This"


def test_e4_oembed_removes_uppercase_script_tag():
    fragment = "<p>Alpha</p><SCRIPT>dropMe()</SCRIPT><p>Beta</p>"
    assert oembed_text(fragment) == "Alpha Beta"


def test_e4_oembed_removes_style_block_with_content():
    fragment = "<style>.tweet { color: red; }</style><p>Body text</p>"
    assert oembed_text(fragment) == "Body text"


def test_e4_oembed_removes_style_with_attributes_multiline_and_child_selector():
    fragment = (
        '<style type="text/css">\n'
        "  div > p {\n"
        "    margin: 0;\n"
        "  }\n"
        "</style>"
        "<p>Styled text</p>"
    )
    assert oembed_text(fragment) == "Styled text"


def test_e4_oembed_removes_multiple_style_blocks_non_greedily():
    fragment = "<style>.a { color: blue; }</style>Middle<style>.b { color: green; }</style>"
    assert oembed_text(fragment) == "Middle"


def test_e4_oembed_removes_uppercase_style_tag():
    fragment = "<STYLE>p { display: none; }</STYLE><p>Visible</p>"
    assert oembed_text(fragment) == "Visible"


def test_e4_oembed_removes_html_comment():
    fragment = "<p>Hello <!-- hidden comment --> World</p>"
    assert oembed_text(fragment) == "Hello World"


def test_e4_oembed_removes_html_comment_containing_gt():
    fragment = "<p>Before</p><!-- a > b and <b>not a tag</b> --><p>After</p>"
    assert oembed_text(fragment) == "Before After"
    assert oembed_text("<p>Start <!-- 1 > 0 -> arrow --> Finish</p>") == "Start Finish"


def test_e4_oembed_removes_multiline_html_comment_with_gt():
    fragment = (
        "<p>Top</p>"
        "<!--\n"
        "  x > y\n"
        "  <span>commented out</span>\n"
        "-->"
        "<p>Bottom</p>"
    )
    assert oembed_text(fragment) == "Top Bottom"


def test_e4_oembed_removes_multiple_html_comments_non_greedily():
    fragment = "<!-- first comment -->Keep<!-- second comment -->"
    assert oembed_text(fragment) == "Keep"


@pytest.mark.parametrize(
    "fragment",
    [
        "<script>onlyScript()</script>",
        "<style>body { color: black; }</style>",
        "<!-- only comment with > inside -->",
        "<style>.x{}</style><!-- c > 0 --><script>x()</script>",
    ],
)
def test_e4_oembed_only_script_style_and_comments_returns_empty(fragment):
    assert oembed_text(fragment) == ""


def test_e4_oembed_combined_script_style_comment_and_entities():
    fragment = (
        "<style>.twitter-tweet > p { font-size: 14px; }</style>"
        "<!-- embed meta: version > 2 -->"
        '<blockquote class="twitter-tweet">'
        "<p>策略 A &amp; B：1 &lt; 2<br>完成回測</p>"
        "&mdash; Quant (@quant_dev) "
        '<a href="https://x.com/quant_dev/status/999">Dec 13, 2026</a>'
        "</blockquote>"
        '<script async src="https://platform.twitter.com/widgets.js" charset="utf-8"></script>'
    )
    assert (
        oembed_text(fragment)
        == "策略 A & B：1 < 2 完成回測 \u2014 Quant (@quant_dev) Dec 13, 2026"
    )
