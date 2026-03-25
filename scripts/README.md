# 海外短视频 AI 自动化流水线

一套用于海外短视频（YouTube/TikTok）内容生产的 AI 自动化工具，支持：脚本转语音、AI 图片生成、视频合成、素材下载、自动上传 YouTube。

## 功能模块

| 脚本 | 功能 |
|------|------|
| `video_workflow.py` | 主工作流：输入文案 → 生成音频 + 图片 |
| `run_all.py` | 批量处理多个文案（并行执行） |
| `assemble_video.py` | 将音频 + 图片 + 字幕合成为竖版视频 |
| `assemble_today.sh` | 批量合成当日所有文案视频 |
| `generate_audio.py` | ElevenLabs TTS 语音生成 |
| `gen_covers.py` | 封面图生成 |
| `gen_video.py` | AI 视频生成 |
| `fetch_footage.py` | 从 Pexels 下载竖版素材视频 |
| `youtube_upload.py` | 自动上传视频到 YouTube |
| `stats_scraper.py` | YouTube 数据统计抓取 |
| `下载素材.py` | 素材批量下载工具 |

## 环境要求

- Python 3.10+
- ffmpeg（需要安装并加入 PATH）

```bash
# macOS
brew install ffmpeg

# Ubuntu
apt install ffmpeg
```

## 安装

```bash
git clone https://github.com/your-username/scripts.git
cd scripts
pip install -r requirements.txt
```

## 配置

**1. 复制并填写环境变量**

```bash
cp .env.example .env
# 编辑 .env，填入你的 API 密钥
```

需要的 API：
- [ElevenLabs](https://elevenlabs.io) — 多语言 TTS
- [lnapi.com](https://lnapi.com) — Gemini 图片生成 / GPT
- [Pexels](https://www.pexels.com/api) — 免费素材视频

**2. 配置 YouTube 上传（可选）**

```bash
cp youtube_client_secrets.json.example youtube_client_secrets.json
# 填入你的 Google Cloud OAuth 凭证
# 首次运行会弹出浏览器授权
```

## 使用方法

### 生成音频 + 图片

```bash
# 单次工作流，交互式输入文案
python3 video_workflow.py

# 批量处理（文案写在 run_all.py 的 SCRIPTS 变量中）
python3 run_all.py
```

### 合成视频

```bash
# 合成当日所有文案视频
bash assemble_today.sh

# 只合成第 3 条，并加 BGM
bash assemble_today.sh 3 bgm=/path/to/music.mp3
```

### 上传 YouTube

```bash
python3 youtube_upload.py
```

### 下载 Pexels 素材

```bash
python3 fetch_footage.py Milano Treno Lago
```

## 输出目录结构

```
~/Desktop/土豆大王/YYYYMMDD/
├── MMDDn_raw.mp3       # 原始音频
├── MMDDn.mp3           # 去除气口后的音频
├── MMDDn.jpg           # AI 生成封面图
└── MMDDn_final.mp4     # 最终合成视频

~/Outputs/YYYYMMDD/
└── MMDDn.txt           # 文案文本存档
```

## License

MIT
