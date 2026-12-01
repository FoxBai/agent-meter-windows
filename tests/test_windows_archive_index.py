"""使用临时账本验证跨进程复用、重新归账、失效和清理。"""
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch

from agent_meter import cli_sessions
from agent_meter.record_cache import records_cache
from windows import backend
from windows.codex_archive_index import DATABASE, ENABLED, CodexArchiveIndex

try:
    import zstandard
except ImportError:
    zstandard = None


@unittest.skipUnless(zstandard, "需要 python-zstandard")
class ArchiveIndexTests(unittest.TestCase):
    now = 1796083200  # 北京时间 12 月 1 日 08:00

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        env = patch.dict(os.environ, {"CODEX_HOME": str(self.home / ".codex")})
        env.start()
        self.addCleanup(env.stop)
        self.settings = self.home / "settings"
        self.settings.mkdir()
        self.marker = self.settings / ENABLED
        self.db = self.settings / DATABASE
        self.active = self.home / ".codex" / "sessions"
        self.archive = self.active.with_name("archived_sessions")
        self.active.mkdir(parents=True)
        self.archive.mkdir()
        self.source = self.active / "private-name.jsonl.zst"
        self.write(self.source, 15)

    def write(self, path, amount):
        event = {"timestamp": self.now - 1, "type": "event_msg", "payload": {"type": "token_count",
                 "info": {"total_token_usage": {"total_tokens": amount}}}}
        raw = ('{"type":"message","text":"private-prompt"}\n' + json.dumps(event) + "\n").encode()
        path.write_bytes(raw if path.suffix == ".jsonl" else zstandard.ZstdCompressor().compress(raw))

    def scan(self, now=None):
        records_cache.clear()
        return backend.histories(self.home, now or self.now, index_directory=self.settings)["Codex"]()["value"]

    def test_opt_in_rollover_and_clear(self):
        expected = self.scan()["periods"]
        self.assertFalse(self.db.exists())
        self.marker.touch()
        self.assertEqual(self.scan()["periods"], expected)
        with patch.object(cli_sessions, "_parse_codex_file", side_effect=AssertionError("重复解压")):
            warm = self.scan()
            self.assertEqual(warm["scan"]["archive_index_hits"], 1)
            self.assertEqual(warm["periods"], expected)
            next_week = self.scan(self.now + 8 * 86400)["periods"]
            self.assertEqual(next_week["7d"]["totals"]["total_tokens"], 0)
            self.assertEqual(next_week["all"]["totals"]["total_tokens"], 15)
        self.assertNotIn(b"private-name", self.db.read_bytes())
        self.assertNotIn(b"private-prompt", self.db.read_bytes())
        self.marker.unlink()
        self.assertEqual(self.scan()["periods"], expected)
        self.assertFalse(self.db.exists())

    def test_replace_move_duplicate_delete_and_new_file(self):
        self.marker.touch()
        self.scan()
        self.write(self.source, 12345)
        self.assertEqual(self.scan()["periods"]["all"]["totals"]["total_tokens"], 12345)
        moved = self.source.rename(self.archive / self.source.name)
        self.assertEqual(self.scan()["scan"]["archive_index_hits"], 0)
        plain = self.active / "private-name.jsonl"
        self.write(plain, 27)
        new = self.archive / "other.jsonl.zstd"
        self.write(new, 10)
        both = self.scan()
        self.assertEqual(both["periods"]["all"]["totals"]["total_tokens"], 37)
        self.assertEqual(both["scan"]["duplicate_copies"], 1)
        moved.unlink()
        plain.unlink()
        self.assertEqual(self.scan()["periods"]["all"]["totals"]["total_tokens"], 10)
        new.unlink()
        self.assertEqual(self.scan()["periods"]["all"]["totals"]["total_tokens"], 0)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM archive").fetchone()[0], 0)

    def test_corrupt_payload_and_unreadable_database_fall_back(self):
        self.marker.touch()
        expected = self.scan()["periods"]
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE archive SET rows=?", (b"invalid",))
        self.assertEqual(self.scan()["periods"], expected)
        self.assertEqual(self.scan()["scan"]["archive_index_hits"], 1)
        self.db.write_bytes(b"broken database")
        self.assertEqual(self.scan()["periods"], expected)
        self.assertEqual(self.scan()["scan"]["archive_index_hits"], 1)

    def test_change_or_disable_during_scan(self):
        with CodexArchiveIndex(self.settings):
            self.marker.touch()
        self.assertFalse(self.db.exists())
        def changing(path):
            self.write(path, 12345)
            return b"[]"
        with CodexArchiveIndex(self.settings) as index:
            index.read(self.source, changing)
        self.assertEqual(self.scan()["scan"]["archive_index_hits"], 0)
        with CodexArchiveIndex(self.settings) as index:
            self.marker.unlink()
            self.assertIsNotNone(index.db)
        self.assertFalse(self.db.exists())

    def test_busy_database_does_not_block_usage_or_erase_index(self):
        self.marker.touch()
        expected = self.scan()["periods"]
        with closing(sqlite3.connect(self.db)) as other:
            other.execute("BEGIN EXCLUSIVE")
            self.assertEqual(self.scan()["periods"], expected)
        self.assertEqual(self.scan()["scan"]["archive_index_hits"], 1)

    def test_inaccessible_preference_keeps_source_and_existing_index(self):
        self.marker.touch()
        expected = self.scan()["periods"]
        original_stat = Path.stat
        def guarded_stat(path, *args, **kwargs):
            if path == self.marker:
                raise PermissionError()
            return original_stat(path, *args, **kwargs)
        with patch.object(Path, "stat", guarded_stat):
            self.assertEqual(self.scan()["periods"], expected)
            self.assertTrue(self.db.is_file())
        self.assertEqual(self.scan()["scan"]["archive_index_hits"], 1)
