#!/usr/bin/env python3
"""
generate_audio.py - 从 Word 文档自动生成音频并剪除气口

用法:
    python3 generate_audio.py <文档路径>

文档格式:
    每个文案用标题标注，例如：
    文案1：0316 意大利模特
    （正文内容...）

    文案2：0317 意大利女模特
    （正文内容...）
"""

import os
import sys
import re
import json
import requests
import subprocess
from datetime import datetime
from pathlib import Path
from docx import Document
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_KEY")
TRIM_SILENCE_SCRIPT = os.path.expanduser("~/.claude/skills/trim-silence/scripts/trim_silence.py")
DESKTOP = os.path.expanduser("~/Desktop")


def get_voices() -> dict:
    """获取 ElevenLabs 所有音色，返回 {name: voice_id} 映射"""
    resp = requests.get(
        "https://api.elevenlabs.io/v1/voices",
        headers={"xi-api-key": ELEVENLABS_API_KEY}
    )
    resp.raise_for_status()
    voices = resp.json()["voices"]
    return {v["name"]: v["voice_id"] for v in voices}


def parse_document(doc_path: str) -> list[dict]:
    """
    解析 Word 文档，返回 [{"index": 1, "voice": "0316 意大利模特", "text": "..."}, ...]
    支持标题样式和纯文本两种格式
    """
    doc = Document(doc_path)
    scripts = []
    current = None

    pattern = re.compile(r"文案\s*(\d+)[：:]\s*(.+)")

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue

        m = pattern.match(text)
        if m:
            if current:
                scripts.append(current)
            current = {
                "index": int(m.group(1)),
                "voice": m.group(2).strip(),
                "text": ""
            }
        elif current is not None:
            current["text"] += text + "\n"

    if current:
        scripts.append(current)

    return scripts


def generate_audio(text: str, voice_id: str, output_path: str):
    """调用 ElevenLabs TTS API 生成音频"""
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json"
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75
        }
    }
    resp = requests.post(url, headers=headers, json=payload)
    resp.raise_for_status()

    with open(output_path, "wb") as f:
        f.write(resp.content)


def trim_silence_audio(input_path: str, output_path: str,
                        silence_db: float = -35, min_silence: float = 0.3, padding: float = 0.05):
    """用 ffmpeg 直接处理音频文件的气口剪辑"""
    import re as _re
    import tempfile, shutil

    # 检测气口
    cmd = [
        "ffmpeg", "-i", input_path,
        "-af", f"silencedetect=noise={silence_db}dB:d={min_silence}",
        "-f", "null", "-"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    output = result.stderr

    starts = [float(x) for x in _re.findall(r"silence_start: ([\d.]+)", output)]
    ends   = [float(x) for x in _re.findall(r"silence_end: ([\d.]+)", output)]
    silences = list(zip(starts, ends))

    # 获取总时长
    cmd2 = ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", input_path]
    dur_result = subprocess.run(cmd2, capture_output=True, text=True)
    import json as _json
    total_dur = float(_json.loads(dur_result.stdout)["format"]["duration"])

    if not silences:
        shutil.copy(input_path, output_path)
        print(f"  未检测到气口，直接复制")
        return

    # 计算保留片段
    segments = []
    prev_end = 0.0
    for s_start, s_end in silences:
        seg_end = s_start + padding
        if seg_end - prev_end > 0.01:
            segments.append((max(0, prev_end), seg_end))
        prev_end = max(prev_end, s_end - padding)
    if total_dur - prev_end > 0.01:
        segments.append((prev_end, total_dur))

    total_silence = sum(e - s for s, e in silences)
    print(f"  检测到 {len(silences)} 个气口，剪掉 {total_silence:.2f}s（节省 {total_silence/total_dur*100:.1f}%）")

    # 拼接音频片段
    with tempfile.TemporaryDirectory() as tmpdir:
        seg_files = []
        for i, (start, end) in enumerate(segments):
            seg_path = os.path.join(tmpdir, f"seg_{i:04d}.mp3")
            subprocess.run([
                "ffmpeg", "-y", "-i", input_path,
                "-ss", str(start), "-to", str(end),
                "-c:a", "libmp3lame", "-q:a", "2",
                seg_path
            ], capture_output=True)
            seg_files.append(seg_path)

        list_path = os.path.join(tmpdir, "list.txt")
        with open(list_path, "w") as f:
            for seg_path in seg_files:
                f.write(f"file '{seg_path}'\n")

        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", list_path, "-c", "copy", output_path
        ], capture_output=True)


def main():
    if len(sys.argv) < 2:
        print("用法: python3 generate_audio.py <Word文档路径>")
        sys.exit(1)

    doc_path = sys.argv[1]
    if not os.path.exists(doc_path):
        print(f"错误: 文件不存在: {doc_path}")
        sys.exit(1)

    # 创建输出文件夹（桌面/土豆大王/日期）
    date_str = datetime.now().strftime("%Y%m%d")
    output_dir = os.path.join(DESKTOP, "土豆大王"�, date_str)
    os.makedirs(output_dir, exist_ok=True)
    print(f"输出文件失: {output_dir}\n")

    # 获取声色列表
    print("正在获取声色列表...")
    voices = get_voices()
    print(f"共 {len(voices)} 个声色\n")

    # 解析文档
    print(f"解析文档: {doc_path}")
    scripts = parse_document(doc_path)
    if not scripts:
        print("错误: 未找到任何文案，请确认文档格式（文案1：声色名）")
        sys.exit(1)
    print(f"找到 {len(scripts)} 个文案\n")

    # 处理每个文案
    for script in scripts:
        idx = script["index"]
        voice_name = script["voice"]
        text = script["text"].strip()

        print(f"[{idx}/{len(scripts)}] 文案{idx}：|voice_name}")

        if not text:
            print(f"  [跳过] 文本为空")
            continue

        # 查找声色 ID
        if voice_name not in voices:
            # 模糊匹配
            matches = [k for k in voices if voice_name in k or k in voice_name]
            if matches:
                voice_name = matches[0]
                print(f"  [模粊匹配] 使用声色: {voice_name}")
            else:
                print(f"  [错误] 找不到声色: {voice_name}，跳过")
                continue

        voice_id = voices[voice_name]
        safe_name = re.sub(r'[^\w\u4e00-\u9fff\-]', '_', voice_name)
        raw_path = os.path.join(output_dir, f"文案{idx}_{safe_name}_raw.mp3")
        final_path = os.path.join(output_dir, f"文案{idx}_{safe_name}.mp3")

        # 生成音频
        print(f"  生成音频（{len(text)} 字）...")
        try:
            generate_audio(text, voice_id, raw_path)
            print(f"  音频弟成完成")
        except Exception as e:
            print(f"  [错误] 音频生成失败: {e}")
            continue

        # 剪除气口
        print(f"  剪晨0�口...")
        trim_silence_audio(raw_path, final_path)

        # 删除原始文件
        if os.path.exists(final_path) and os.path.exists(raw_path):
            os.remove(raw_path)

        print(f"  完成 → {os.path.basename(final_path)}\n")

    print(f"全部完成！文件保存在: {output_dir}")


if __name__ == "__main__":
    main()
