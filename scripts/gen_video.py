#!/usr/bin/env python3
"""
gen_video.py - 异步调用 lnapi.com /v1/videos 生成视频

用法:
    python3 gen_video.py "提示词" [秒数]
    python3 gen_video.py "A woman walking on Italian street" 5
"""

import requests
import time
import sys
import os
from datetime import datetime
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

API_KEY = os.getenv("GEN_VIDEO_KEY")
