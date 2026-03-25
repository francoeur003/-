#!/usr/bin/env python3
"""
assemble_batch.py - 批量并行生成视频

用法:
  python3 assemble_batch.py <日期> [文案数量] [bgm]

示例:
  python3 assemble_batch.py 0320          # 跑当天全部（自动检测文案数量）
  python3 assemble_batch.py 0320 5        # 明确指定5个文案
  python3 assemble_batch.py 0320 5 none   # 不加BGM
"""

import sys, os, subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

DATE_STR   = sys.argv[1] if len(sys.argv) > 1 else None
N_SCRIPTS  = int(sys.argv[2]) if len(sys.argv) > 2 else None
BGM        = sys.argv[3] if len(sys.argv) > 3 else "none"

if not DATE_STR:
    print("用法: python3 assemble_batch.py <日期> [文案数量] [bgm]")
    print("示例: python3 assemble_batch.py 0320 5 none")
    sys.exit(1)

AUDIO_DIR  = os.path.expanduser(f"~/Desktop/土豆大王/202{DATE_STR[0]}{DATE_STR[1]}{DATE_STR[2]}{DATE_STR[3] if len(DATE_STR)==4 else ''}")
# 构建年份：0320 → 20260320
year = "2026"
FULL_DATE  = f"{year}{DATE_STR}"
OUTPUT_DIR = os.path.expanduser(f"~/Desktop/土豆大王/{FULL_DATE}")
TXT_DIR    = os.path.expanduser(f"~/Outputs/{FULL_DATE}")
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSEMBLE   = os.path.join(SCRIPT_DIR, "assemble_video.py")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# 自动检测文案数量
if N_SCRIPTS is None:
    found = sorted(Path(OUTPUT_DIR).glob(f"{DATE_STR}文案*.mp3"))
    N_SCRIPTS = len(found)
    if N_SCRIPTS == 0:
        print(f"在 {OUTPUT_DIR} 未找到任何 {DATE_STR}文案*.mp3")
        sys.exit(1)
    print(f"自动检测到 {N_SCRIPTS} 个文案")

def run_one(n):
    audio  = os.path.join(OUTPUT_DIR, f"{DATE_STR}文案{n}.mp3")
    txt    = os.path.join(TXT_DIR,    f"{DATE_STR}文案{n}.txt")
    cover  = os.path.join(OUTPUT_DIR, f"{DATE_STR}文案{n}.jpg")
    output = os.path.join(OUTPUT_DIR, f"{DATE_STR}文案{n}_v1.mp4")

    for f, label in [(audio, "音频"), (txt, "文案"), (cover, "封面")]:
        if not os.path.exists(f):
            return n, False, f"{label}文件不存在: {f}"

    cmd = ["python3", ASSEMBLE, audio, txt, cover, output, BGM]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        return n, False, r.stderr[-200:]
    # 提取最后一行摘要
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
    summary = "\n  ".join(lines[-3:])
    return n, True, summary

print(f"{'='*50}")
print(f"批量生成 {DATE_STR} 共 {N_SCRIPTS} 个文案  BGM={BGM}")
print(f"{'='*50}\n")

results = {}
with ThreadPoolExecutor(max_workers=N_SCRIPTS) as ex:
    futs = {ex.submit(run_one, n): n for n in range(1, N_SCRIPTS + 1)}
    for fut in as_completed(futs):
        n, ok, msg = fut.result()
        status = "✅" if ok else "❌"
        print(f"[文案{n}] {status}\n  {msg}\n")
        results[n] = ok

success = sum(results.values())
print(f"完成 {success}/{N_SCRIPTS}  →  {OUTPUT_DIR}")
