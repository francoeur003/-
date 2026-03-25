#!/usr/bin/env python3
"""
fetch_footage.py - 从 Pexels 按关键词批量下载竖版(9:16)素材
用法:
  python3 fetch_footage.py                    # 下载默认关键词
  python3 fetch_footage.py Milano Treno Lago  # 指定关键词
"""

import sys, os, re, json, urllib.request, urllib.parse
import requests
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

PEXELS_KEY = os.getenv("PEXELS_KEY")
OUTPUT_BASE = os.path.expanduser("~/Desktop/整理/意大利素材库/每日素材")
PER_KEYWORD = 5   # 每个关键词下载几条

DEFAULT_KEYWORDS = [
    "Milano", "Chiasso", "Lugano", "Svizzera",
    "Stazione ferroviaria", "Treno Italia", "Lago Svizzera", "Montagna Italia"
]

HEADERS = {"Authorization": PEXELS_KEY}

def search_videos(keyword, per_page=PER_KEYWORD):
    """搜索竖版HD视频，返回下载候选列表"""
    try:
        r = requests.get(
            "https://api.pexels.com/videos/search",
            headers=HEADERS,
            params={"query": keyword, "orientation": "portrait",
                    "size": "large", "per_page": per_page},
            timeout=15
        )
        r.raise_for_status()
        return r.json().get("videos", [])
    except Exception as e:
        print(f"  [搜索失败] {keyword}: {e}")
        return []

