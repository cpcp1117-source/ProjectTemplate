import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from src.discord_tools import sync, textutil


FIRST = "https://x.com/example/status/123"
SECOND = "https://x.com/example/status/456"


class XTextTests(unittest.TestCase):
    def test_extracts_normalized_urls_once_in_order(self):
        text = (
            "<https://mobile.twitter.com/example/status/123?s=20#post> "
            "[post](https://www.x.com/example/status/456#post) "
            f"{FIRST}."
        )
        self.assertEqual(textutil.extract_x_status_urls(text), [FIRST, SECOND])

    def test_rejects_other_hosts_and_invalid_status_paths(self):
        text = (
            "https://x.com.example.test/example/status/123 "
            "https://example.test/example/status/123 "
            "https://x.com/example/status/123abc "
            "https://x.com/example/status/123A "
            "https://x.com/example/status/123_ "
            "https://x.com/example/statuses/123 "
            "https://x.com/example/web/status/123 "
            "https://x.com/Abcdefghijk12345/status/123 "
            "https://x.com/帳號/status/123 "
            "https://x.com/example/status/１２３ "
            "https://x.com/example/status/"
        )
        self.assertEqual(textutil.extract_x_status_urls(text), [])

    def test_extracts_urls_with_wrappers_and_id_suffixes(self):
        for text in (
            "<http://WWW.TWITTER.COM/example/status/123>",
            "(https://x.com/example/status/123/photo/1)",
            "[https://x.com/example/status/123/video/1]",
            "https://x.com/example/status/123/",
            "https://x.com/example/status/123,下一句",
            "https://x.com/example/status/123，下一句",
            "https://x.com/example/status/123下一句",
            "（https://x.com/example/status/123）",
            "https://x.com/example/status/123-extra",
            "https://x.com/example/status/123.4",
        ):
            with self.subTest(text=text):
                self.assertEqual(textutil.extract_x_status_urls(text), [FIRST])

    def test_deduplicates_ids_preserving_first_account_and_order(self):
        text = (
            "http://Mobile.Twitter.Com/Abcdefghij_1234/status/456 "
            "https://x.com/i/web/status/123 "
            "https://x.com/i/status/456 "
            "https://x.com/another/status/123 "
            "https://x.com/i/status/789 "
            "https://x.com/a/status/100"
        )
        self.assertEqual(textutil.extract_x_status_urls(text), [
            "https://x.com/Abcdefghij_1234/status/456",
            "https://x.com/i/status/123",
            "https://x.com/i/status/789",
            "https://x.com/a/status/100",
        ])

    def test_strips_tags_before_unescaping_and_collapsing_spaces(self):
        fragment = '<blockquote><p class="a>b">Hi<br> &amp;\n&lt;b&gt;</p><!-- comment --> <a>A&nbsp;B</a></blockquote>'
        self.assertEqual(textutil.oembed_text(fragment), "Hi & <b> A B")
        self.assertEqual(textutil.oembed_text("<p>\t</p>"), "")

    def test_removes_scripts_styles_and_comments_with_their_contents(self):
        fragment = (
            'A<!-- > <script> -->B<SCRIPT data-test="a>b">\n'
            'if (a > b) { hidden(); }</sCrIpT>C'
            '<style>\np > a { color: red; }</style>D &lt;style&gt;'
        )
        self.assertEqual(textutil.oembed_text(fragment), "A B C D <style>")


class XSyncTests(unittest.TestCase):
    def test_fetch_sends_only_the_normalized_url_and_omit_script(self):
        response = io.BytesIO(json.dumps({"html": "<p>A &amp; B</p>"}).encode())
        with patch.object(sync, "urlopen", return_value=response) as open_url:
            self.assertEqual(sync._fetch_x_text(FIRST), "A & B")
        url = urlsplit(open_url.call_args.args[0])
        self.assertEqual((url.scheme, url.netloc, url.path), ("https", "publish.twitter.com", "/oembed"))
        self.assertEqual(parse_qs(url.query), {"omit_script": ["1"], "url": [FIRST]})
        self.assertEqual(open_url.call_args.kwargs, {"timeout": 15})

    def test_fetch_handles_http_network_timeout_and_invalid_payloads(self):
        for error in (
            HTTPError("https://example.test", 429, "limited", {}, None),
            URLError("offline"),
            TimeoutError(),
        ):
            with self.subTest(error=error), patch.object(sync, "urlopen", side_effect=error):
                self.assertEqual(sync._fetch_x_text(FIRST), "(無法取得)")
        for payload in (b"{}", b"[]", b'{"html": null}', b"invalid JSON"):
            with self.subTest(payload=payload):
                with patch.object(sync, "urlopen", return_value=io.BytesIO(payload)):
                    self.assertEqual(sync._fetch_x_text(FIRST), "(無法取得)")

    def test_default_supplement_cache_across_threads_and_full_no_x(self):
        settings = {"sync": {"default_bot": "Shinano"}, "threads": {"one": "1", "two": "2"}}
        message = {
            "id": "1",
            "timestamp": "2026-01-01T00:00:00Z",
            "content": f"{FIRST} {SECOND}",
            "embeds": [{"title": "preview"}],
        }
        repeated = dict(message, content="https://twitter.com/example/status/456?s=20")
        replies = [{"name": "one"}, {"name": "two"}, [message], [repeated]]
        with TemporaryDirectory() as temporary, contextlib.redirect_stdout(io.StringIO()):
            root = Path(temporary)
            events = Mock()
            events.open_url.side_effect = [
                io.BytesIO(b'{"html":"<p>first</p>"}'),
                TimeoutError(),
            ]
            with (
                patch.object(sync, "PROJECT_ROOT", root),
                patch.object(sync, "load_config", return_value=settings),
                patch.object(sync, "get_token", return_value="mock-test-token"),
                patch.object(sync, "request_json", side_effect=replies) as discord,
                patch.object(sync, "urlopen", events.open_url),
                patch.object(sync.time, "sleep", events.sleep),
            ):
                self.assertEqual(sync.main([]), 0)
                output = root / "knowledge" / "discord"
                self.assertTrue((output / "one.md").read_text(encoding="utf-8").endswith(
                    "- 嵌入: preview\n- X貼文內文: first\n- X貼文內文: (無法取得)\n"
                ))
                self.assertIn("- X貼文內文: (無法取得)", (output / "two.md").read_text(encoding="utf-8"))
                self.assertEqual([event[0] for event in events.mock_calls], ["open_url", "sleep", "open_url"])
                events.sleep.assert_has_calls([call(0.5)])

                events.reset_mock()
                discord.side_effect = replies
                self.assertEqual(sync.main(["--full", "--no-x"]), 0)
                self.assertNotIn("X貼文內文", (output / "one.md").read_text(encoding="utf-8"))
                self.assertEqual(events.mock_calls, [])
