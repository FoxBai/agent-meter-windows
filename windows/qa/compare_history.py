"""用两个已解压的 Windows 便携包对照本机刷新耗时，输出不含账户或用量明细。"""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import time


@dataclass
class Trial:
    first: float
    complete: float
    files: int


def measure(executable, settings):
    started = time.perf_counter()
    with subprocess.Popen([str(executable), "--history-worker", "--prices-dir", str(settings)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8") as process:
        try:
            process.stdin.write('{"command":"refresh","progress":true}\n')
            process.stdin.close()
            first = last = result = None
            for line in process.stdout:
                elapsed = time.perf_counter() - started
                frame = json.loads(line)
                if "recent_codex" in frame and result is None:
                    last = frame["recent_codex"]
                    if first is None:
                        first = elapsed
                elif "history" in frame and first is not None and result is None:
                    codex = frame["history"]["Codex"]
                    if codex["status"] != "available" or last["read"] != last["total"]:
                        raise ValueError("Codex 日志未读完整，此轮不计时")
                    periods = codex["value"]["periods"]
                    if any(periods[k]["totals"]["total_tokens"] != last[p]
                           for k, p in (("today", "today"), ("7d", "week"))):
                        raise ValueError("近期小计与完整统计不一致")
                    result = Trial(first, elapsed, last["read"])
                else:
                    raise ValueError("未收到预期的用量结果，请确认有可读取的 Codex 日志")
            if process.wait() or result is None:
                raise ValueError("采集进程未正常返回结果")
            return result
        finally:
            if process.poll() is None:
                process.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="基准版本的 AgentMeter 文件夹")
    parser.add_argument("candidate", type=Path, help="待测版本的 AgentMeter 文件夹")
    args = parser.parse_args()
    programs = {name: (folder / "backend" / "AgentMeterBackend.exe").resolve()
                for name, folder in (("基准版", args.baseline), ("待测版", args.candidate))}
    if not all(path.is_file() for path in programs.values()):
        parser.error("两个参数均应指向解压后含 backend 的 AgentMeter 文件夹")
    results = {name: [] for name in programs}
    with tempfile.TemporaryDirectory(prefix="agent-meter-benchmark-") as folder:
        settings = Path(folder)
        (settings / "codex-archive-index.enabled").touch()
        print("使用基准版建立临时索引，完成后开始交替计时。", flush=True)
        measure(programs["基准版"], settings)
        for pair in range(3):
            order = list(programs) if pair % 2 == 0 else list(reversed(programs))
            for name in order:
                trial = measure(programs[name], settings)
                results[name].append(trial)
                print(f"第 {pair+1} 组 · {name} · 首条小计 {trial.first:.2f} 秒 · "
                      f"完整统计 {trial.complete:.2f} 秒 · 已读 {trial.files} 份", flush=True)
    for name, trials in results.items():
        print(f"{name}完整统计中位数 {median(t.complete for t in trials):.2f} 秒")


if __name__ == "__main__":
    main()
