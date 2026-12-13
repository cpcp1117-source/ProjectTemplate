import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from src.discord_tools import config, http, post, sync, textutil


TOKEN = "mock-test-token"


class TextTests(unittest.TestCase):
    def test_split_prefers_paragraph_line_space_then_hard_cut(self):
        for original, limit, expected in (
            ("aaa\n\nbb\nccc", 9, ["aaa", "bb\nccc"]),
            ("aaa\nbb cc", 8, ["aaa", "bb cc"]),
            ("aaa bb cc", 8, ["aaa bb", "cc"]),
            ("abcdefg", 3, ["abc", "def", "g"]),
            ("  a  b  ", 8, ["a  b"]),
            ("\t \n", 2, []),
        ):
            with self.subTest(original=original, limit=limit):
                actual = textutil.split_message(original, limit)
                self.assertEqual(actual, expected)
                self.assertTrue(all(0 < len(part) <= limit for part in actual))
                self.assertEqual("".join(original.split()), "".join("".join(actual).split()))

    def test_slug(self):
        examples = {
            "AI交易知識": "ai交易知識",
            "Hello World!": "hello-world",
            "a/b:c": "a-b-c",
            "???": "untitled",
            "日本・한국": "日本-한국",
        }
        for name, expected in examples.items():
            with self.subTest(name=name):
                self.assertEqual(textutil.slugify(name), expected)

    def test_markdown_optional_fields(self):
        message = {
            "timestamp": "2026-01-01T00:00:00+00:00",
            "content": "line one\nline two",
            "attachments": [{"filename": "a.txt", "url": "https://example.test/a"}],
            "embeds": [{"title": "Title"}, {"url": "https://example.test"}, {}],
        }
        self.assertEqual(
            textutil.message_to_markdown(message),
            "### unknown · 2026-01-01T00:00:00+00:00\nline one\nline two\n"
            "- 附件: a.txt https://example.test/a\n- 嵌入: Title\n- 嵌入: https://example.test",
        )
        self.assertEqual(
            textutil.message_to_markdown({"author": {"username": "user"}, "timestamp": "stamp"}),
            "### user · stamp",
        )

    def test_secret_labels_and_boundaries(self):
        discord = ".".join(("M" + "a" * 23, "b" * 6, "c" * 27))
        key = "d" * 64
        self.assertEqual(
            textutil.find_secrets(f"{TOKEN} {TOKEN} {discord} ({key})", {"TEST_TOKEN": TOKEN}),
            ["known:TEST_TOKEN", "pattern:discord-token", "pattern:api-key-64"],
        )
        self.assertEqual(textutil.find_secrets(key + "e tiny", {"SHORT": "tiny"}), [])


class ConfigTests(unittest.TestCase):
    def test_config_and_secret_precedence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            secret_file = root / ".env"
            secret_file.write_text(
                "# comment\n\nDISCORD_Shinano_BOT_TOKEN='file-value'\n"
                'SECOND_KEY="value=with=equals"\nIGNORE=other\n',
                encoding="utf-8",
            )
            settings = root / "discord.toml"
            settings.write_text('[sync]\ndefault_bot = "Shinano"\n', encoding="utf-8")
            with patch.dict(os.environ, {"DISCORD_Shinano_BOT_TOKEN": TOKEN}, clear=True):
                secrets = config.load_secrets(secret_file)
                self.assertEqual(config.get_token("Shinano", secrets), TOKEN)
            self.assertEqual(secrets["SECOND_KEY"], "value=with=equals")
            self.assertNotIn("IGNORE", secrets)
            self.assertEqual(config.load_config(settings)["sync"]["default_bot"], "Shinano")
            with self.assertRaisesRegex(ValueError, "DISCORD_Essex_BOT_TOKEN"):
                config.get_token("Essex", secrets)


class EnvOnlyTests(unittest.TestCase):
    def test_env_only_token_found_regardless_of_name_case(self):
        with tempfile.TemporaryDirectory() as temporary:
            missing_file = Path(temporary) / "absent.env"
            with patch.dict(os.environ, {"DISCORD_Essex_BOT_TOKEN": TOKEN}, clear=True):
                secrets = config.load_secrets(missing_file)
                self.assertEqual(config.get_token("Essex", secrets), TOKEN)


class HTTPTests(unittest.TestCase):
    def test_retry_headers_and_response(self):
        error = HTTPError("https://example.test", 429, "limited", {}, io.BytesIO(b'{"retry_after": 0.25}'))
        with patch.object(http, "urlopen", side_effect=[error, io.BytesIO(b'{"id":"1"}')]) as open_url:
            with patch.object(http.time, "sleep") as sleep:
                self.assertEqual(http.request_json("/channels/1", TOKEN), {"id": "1"})
        sleep.assert_called_once_with(0.25)
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://discord.com/api/v10/channels/1")
        self.assertEqual(request.get_header("Authorization"), f"Bot {TOKEN}")
        self.assertEqual(request.get_header("User-agent"), "DiscordBot (local-sync, 1.0)")

    def test_retry_limit_and_sanitized_error(self):
        errors = [
            HTTPError("https://example.test", 429, "limited", {}, io.BytesIO(b'{"retry_after": 1}'))
            for _ in range(6)
        ]
        with patch.object(http, "urlopen", side_effect=errors) as open_url:
            with patch.object(http.time, "sleep") as sleep:
                with self.assertRaisesRegex(http.DiscordHTTPError, "HTTP 429"):
                    http.request_json("/channels/1", TOKEN)
        self.assertEqual(open_url.call_count, 6)
        self.assertEqual(sleep.call_count, 5)
        body = json.dumps({"message": f"denied {TOKEN}"}).encode()
        error = HTTPError("https://example.test", 403, "forbidden", {}, io.BytesIO(body))
        with patch.object(http, "urlopen", side_effect=error):
            with self.assertRaisesRegex(http.DiscordHTTPError, r"^HTTP 403 denied \[REDACTED\]$"):
                http.request_json("/channels/1", TOKEN)


class SyncTests(unittest.TestCase):
    @staticmethod
    def message(number):
        return {
            "id": str(number),
            "timestamp": f"2026-01-01T00:{number // 60:02}:{number % 60:02}Z",
            "content": f"message-{number:03}",
        }

    def test_pagination_incremental_and_full(self):
        settings = {"sync": {"default_bot": "Shinano"}, "threads": {"topic": "1"}}
        messages = [self.message(number) for number in range(101, 0, -1)]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with (
                patch.object(sync, "PROJECT_ROOT", root),
                patch.object(sync, "load_config", return_value=settings),
                patch.object(sync, "get_token", return_value=TOKEN) as get_token,
                patch.object(sync, "request_json") as request,
                contextlib.redirect_stdout(io.StringIO()) as stdout,
            ):
                request.side_effect = [{"name": "AI交易知識"}, messages[:100], messages[100:]]
                self.assertEqual(sync.main([]), 0)
                get_token.assert_called_once_with("Shinano")
                self.assertEqual(request.call_args.args[0], "/channels/1/messages?limit=100&before=2")
                path = root / "knowledge" / "discord" / "ai交易知識.md"
                initial = path.read_text(encoding="utf-8")
                self.assertTrue(initial.startswith(sync.WARNING + "\n\n"))
                self.assertLess(initial.index("message-001"), initial.index("message-101"))

                request.side_effect = [{"name": "AI交易知識"}, [self.message(102), messages[0]]]
                self.assertEqual(sync.main(["--thread", "topic"]), 0)
                updated = path.read_text(encoding="utf-8")
                self.assertTrue(updated.startswith(initial + "\n"))
                self.assertEqual(updated.count("message-101"), 1)
                state = json.loads(path.with_name(".state.json").read_text(encoding="utf-8"))
                self.assertEqual(state, {"1": "102"})
                self.assertIn("topic: 新增 1 則", stdout.getvalue())

                request.side_effect = [{"name": "AI交易知識"}, [self.message(1)]]
                self.assertEqual(sync.main(["--full"]), 0)
                self.assertNotIn("message-102", path.read_text(encoding="utf-8"))


class PostTests(unittest.TestCase):
    def setUp(self):
        settings = {"channels": {"progress": "1", "results": "2"}, "threads": {"topic": "3"}}
        self.enterContext(patch.object(post, "load_config", return_value=settings))
        self.enterContext(patch.object(post, "load_secrets", return_value={"DISCORD_Shinano_BOT_TOKEN": TOKEN}))
        self.request = self.enterContext(patch.object(post, "request_json"))
        self.stdout = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.stderr = self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.args = ["--bot", "Shinano"]

    def test_dry_run_and_secret_rejection(self):
        args = self.args + ["--target", "progress", "--dry-run", "--text"]
        self.assertEqual(post.main(args + ["hello"]), 0)
        self.assertIn("progress (1)", self.stdout.getvalue())
        self.assertIn("hello", self.stdout.getvalue())
        self.assertEqual(post.main(args + [TOKEN]), 1)
        self.assertEqual(self.stderr.getvalue(), "known:DISCORD_Shinano_BOT_TOKEN\n")
        self.request.assert_not_called()

    def test_file_sends_last_segment_with_attachment(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "message.txt"
            source.write_text("x" * 2000 + "\nlast part", encoding="utf-8")
            attachment = root / "notes.txt"
            attachment.write_bytes(b"attachment bytes")
            self.request.side_effect = [{"id": "10"}, {"id": "11"}]
            self.assertEqual(post.main(self.args + [
                "--target", "thread:topic", "--file", str(source), "--attach", str(attachment),
            ]), 0)
        first, last = self.request.call_args_list
        self.assertEqual(first.args[0], "/channels/3/messages")
        self.assertEqual(first.kwargs["method"], "POST")
        self.assertEqual(json.loads(first.kwargs["body"])["content"], "x" * 2000)
        self.assertTrue(last.kwargs["content_type"].startswith("multipart/form-data; boundary="))
        self.assertIn(b'"content": "last part"', last.kwargs["body"])
        self.assertIn(b'name="files[0]"; filename="notes.txt"', last.kwargs["body"])
        self.assertIn(b"attachment bytes", last.kwargs["body"])
        self.assertEqual(self.stdout.getvalue(), "10\n11\n")
