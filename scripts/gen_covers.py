#!/usr/bin/env python3
import urllib.request, json, base64, re, sys, os
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

API_KEY = os.getenv("IMAGE_KEY")
OUTPUT_DIR = "/Users/abo/Desktop/土豆大王/20260318"
os.makedirs(OUTPUT_DIR, exist_ok=True)
