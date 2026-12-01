"""Windows 可选的本机压缩账本索引。仅保存解析后的请求时间、模型和分类计数。"""
import hashlib
import os
from pathlib import Path
import sqlite3
import stat


ENABLED = "codex-archive-index.enabled"
# 调整解析口径或行格式时递增版本，避免复用旧口径的计数。
DATABASE = "codex-archive-index-v1.sqlite3"
MAX_ENTRY = 8 * 1024 * 1024


def _stamp(path):
    stat = path.stat()
    return f"{stat.st_dev}:{stat.st_ino}:{stat.st_size}:{stat.st_mtime_ns}"


class CodexArchiveIndex:
    def __init__(self, directory):
        self.directory = Path(directory) if directory else None
        self.db = None
        self.corrupt = False
        self.present = set()
        self.hits = 0

    def _enabled(self):
        try:
            return stat.S_ISREG((self.directory / ENABLED).stat().st_mode)
        except FileNotFoundError:
            return False
        except OSError:
            # 设置暂不可读时走源日志，并保留已有索引。
            return None

    def __enter__(self):
        if not self.directory:
            return self
        enabled = self._enabled()
        if enabled is False:
            self._remove_files()
        elif enabled:
            try:
                self._open()
            except sqlite3.DatabaseError as exc:
                self._failed(exc)
                if self.corrupt and self._remove_files():
                    try:
                        self._open()
                    except sqlite3.Error as retry:
                        self._failed(retry)
        return self

    def _open(self):
        self.corrupt = False
        self.db = sqlite3.connect(self.directory / DATABASE, timeout=0.1)
        self.db.execute("CREATE TABLE IF NOT EXISTS archive "
                        "(key BLOB PRIMARY KEY, stamp TEXT, digest BLOB, rows BLOB)")

    def _failed(self, exc):
        # Python 3.10 的 sqlite3 尚不提供 sqlite_errorcode。占用、只读和磁盘满都保留原库。
        self.corrupt = str(exc) in {"file is not a database", "database disk image is malformed"}
        self._close()

    def _remove_files(self):
        try:
            (self.directory / DATABASE).unlink(missing_ok=True)
            (self.directory / (DATABASE + "-journal")).unlink(missing_ok=True)
            return True
        except OSError:
            return False

    def _close(self):
        if self.db is not None:
            self.db.close()
            self.db = None

    def __exit__(self, kind, value, traceback):
        if self.db is not None:
            try:
                if kind is None:
                    # 只保留本次真实枚举、成功选择的压缩副本。索引从不参与发现会话。
                    stale = [(key,) for key, in self.db.execute("SELECT key FROM archive")
                             if key not in self.present]
                    self.db.executemany("DELETE FROM archive WHERE key=?", stale)
                    self.db.commit()
            except sqlite3.Error as exc:
                self._failed(exc)
            finally:
                self._close()
        if self.directory and (self.corrupt or self._enabled() is False):
            # 扫描中关闭开关时，等连接释放后清理。中途退出则在下次刷新补做。
            self._remove_files()

    def read(self, path, read_source):
        if self.db is None:
            return read_source(path)
        key = hashlib.sha256(os.fsencode(os.path.normcase(os.path.abspath(path)))).digest()
        stamp = _stamp(path)
        self.present.add(key)
        try:
            item = self.db.execute("SELECT digest, rows FROM archive WHERE key=? AND stamp=? AND length(rows)<=?",
                                   (key, stamp, MAX_ENTRY)).fetchone()
            if item and isinstance(item[1], bytes) and hashlib.sha256(item[1]).digest() == item[0]:
                # 源文件权限可能已变。只有本次仍能打开的文件才计入结果。
                with path.open("rb"):
                    pass
                self.hits += 1
                return item[1]
        except sqlite3.Error as exc:
            self._failed(exc)
        rows = read_source(path)
        if self.db is not None and len(rows) <= MAX_ENTRY and _stamp(path) == stamp:
            try:
                self.db.execute("INSERT OR REPLACE INTO archive VALUES (?, ?, ?, ?)",
                                (key, stamp, hashlib.sha256(rows).digest(), rows))
            except sqlite3.Error as exc:
                self._failed(exc)
        return rows
