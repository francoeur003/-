#!/usr/bin/env python3
"""
footage_manager.py - 素材下载 → 截帧 → 筛选 → 裁切 一体化工具

用法:
  # 1. 下载并截帧（人工看图后再执行下一步）
  python3 footage_manager.py download --keywords "Glacier Express" "Swiss train" --out ~/Desktop/土豆大王/冰川列车 --count 20

  # 2. 裁切（keep=保留不裁, trim=裁切到指定秒, delete=删除）
  python3 footage_manager.py trim --dir ~/Desktop/土豆大王/冰川列车 --rules rules.json

rules.json 格式:
  {
    "冰川列车_01": "delete",
    "冰川列车_02": "keep",
    "冰川列车_16": "trim:1.5"
  }
"""

import sys, os, re, json, subprocess, requests
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

PEXELS_KEY = os.getenv("PEXELS_KEY")
HEADERS    = {"Authorization": PEXELS_KEY}


# ── 工具函数 ────────────────────────────────────────────────────────────────

def safe_name(s):
    return re.sub(r'[^\w\u4e00-\u9fff\-]', '_', s)[:50]

def search_videos(keyword, per_page=10):
    try:
        r = requests.get("https://api.pexels.com/videos/search", headers=HEADERS,
                         params={"query": keyword, "orientation": "portrait",
                                 "size": "large", "per_page": per_page}, timeout=15)
        r.raise_for_status()
        return r.json().get("videos", [])
    except Exception as e:
        print(f"  [搜索失败] {keyword}: {e}")
        return []

def best_file(video, min_height=1080):
    files = video.get("video_files", [])
    portrait = [f for f in files if f.get("height", 0) > f.get("width", 0)]
    if not portrait: portrait = files
    hd = [f for f in portrait if f.get("height", 0) >= min_height]
    pool = hd if hd else portrait
    pool.sort(key=lambda f: f.get("height", 0) * f.get("width", 0), reverse=True)
    return pool[0] if pool else None

def download_file(url, path):
    r = requests.get(url, timeout=120, stream=True)
    r.raise_for_status()
    size = 0
    with open(path, "wb") as f:
        for chunk in r.iter_content(chunk_size=1024*1024):
            f.write(chunk); size += len(chunk)
    return size

def extract_frame(video_path, out_path, t=2):
    subprocess.run(["ffmpeg", "-y", "-i", video_path, "-ss", str(t),
                    "-vframes", "1", "-q:v", "2", out_path],
                   capture_output=True)

def trim_video(src, dst, start):
    subprocess.run(["ffmpeg", "-y", "-i", src, "-ss", str(start),
                    "-c:v", "libx264", "-c:a", "aac", "-preset", "fast", dst],
                   capture_output=True)


# ── 下载命令 ────────────────────────────────────────────────────────────────

def cmd_download(keywords, out_dir, count, prefix):
    os.makedirs(out_dir, exist_ok=True)
    frames_dir = os.path.join(out_dir, "_frames")
    os.makedirs(frames_dir, exist_ok=True)

    downloaded, seen_ids = [], set()
    print(f"目标: {count} 个视频 | 关键词: {keywords}")
    print(f"输出: {out_dir}\n")

    for kw in keywords:
        if len(downloaded) >= count: break
        print(f"🔍 {kw}")
        for v in search_videos(kw, per_page=15):
            if len(downloaded) >= count: break
            vid_id = v.get("id")
            if vid_id in seen_ids: continue
            seen_ids.add(vid_id)
            f = best_file(v)
            if not f: continue
            w, h = f.get("width", 0), f.get("height", 0)
            n    = len(downloaded) + 1
            name = f"{prefix}_{n:02d}_{w}x{h}"
            path = os.path.join(out_dir, name + ".mp4")
            try:
                size = download_file(f["link"], path)
                # 立即截帧
                for t, label in [(0, "0s"), (2, "2s"), (4, "4s")]:
                    extract_frame(path, os.path.join(frames_dir, f"{name}_{label}.jpg"), t)
                print(f"  [{n:02d}] ✅ {name}.mp4  ({size//1024//1024}MB)")
                downloaded.append(name)
            except Exception as e:
                print(f"  [{n:02d}] ❌ {e}")

    print(f"\n完成！下载 {len(downloaded)} 个")
    print(f"📁 视频: {out_dir}")
    print(f"📁 截帧: {frames_dir}")
    print(f"\n查看截帧后，生成 rules.json 执行裁切:")
    print(f'  {{"PREFIX_01": "keep", "PREFIX_02": "trim:1.5", "PREFIX_03": "delete"}}')


# ── 裁切命令 ────────────────────────────────────────────────────────────────

def cmd_trim(video_dir, rules):
    kept = deleted = trimmed = 0
    for filename in sorted(os.listdir(video_dir)):
        if not filename.endswith(".mp4"): continue
        stem = filename[:-4]   # 去掉 .mp4
        # 匹配 rules：stem 或 stem 的前缀
        rule = rules.get(stem) or next((v for k, v in rules.items() if stem.startswith(k)), "keep")

        path = os.path.join(video_dir, filename)

        if rule == "delete":
            os.remove(path)
            print(f"  🗑  {filename}")
            deleted += 1

        elif rule == "keep":
            print(f"  ✅  {filename}（不裁）")
            kept += 1

        elif rule.startswith("trim:"):
            start = float(rule.split(":")[1])
            tmp   = path + ".tmp.mp4"
            trim_video(path, tmp, start)
            os.replace(tmp, path)
            print(f"  ✂️  {filename}（从 {start}s 开始）")
            trimmed += 1

        else:
            print(f"  ⚠️  {filename}: 未知规则 '{rule}'，跳过")

    print(f"\n完成 | 保留:{kept}  裁切:{trimmed}  删除:{deleted}")


# ── 入口 ────────────────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser(description="素材管理工具")
    sub = parser.add_subparsers(dest="cmd")

    # download
    dl = sub.add_parser("download", help="从Pexels下载并截帧")
    dl.add_argument("--keywords", nargs="+", required=True)
    dl.add_argument("--out",      required=True)
    dl.add_argument("--count",    type=int, default=20)
    dl.add_argument("--prefix",   default="素材")

    # trim
    tr = sub.add_parser("trim", help="按rules.json执行裁切/删除")
    tr.add_argument("--dir",   required=True)
    tr.add_argument("--rules", required=True, help="rules.json路径")

    args = parser.parse_args()

    if args.cmd == "download":
        cmd_download(args.keywords, os.path.expanduser(args.out),
                     args.count, args.prefix)
    elif args.cmd == "trim":
        rules = json.load(open(args.rules))
        cmd_trim(os.path.expanduser(args.dir), rules)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
