#!/usr/bin/env python3
"""
youtube_upload.py - 自动上传视频到多个 YouTube 账号并定时发布

用法:
  python3 youtube_upload.py --setup 1        # 首次授权账号1（浏览器登录）
  python3 youtube_upload.py --setup 2        # 首次授权账号2
  python3 youtube_upload.py                  # 上传今天所有文案视频（下午4点发布）
  python3 youtube_upload.py --account 1      # 只上传账号1对应的文案1
"""

import os, sys, json, re, pickle, datetime, requests, argparse
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
from pathlib import Path
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# ── 配置 ─────────────────────────────────────────────────────────────────
SECRETS_FILE = os.path.expanduser("~/scripts/youtube_client_secrets.json")
TOKENS_DIR   = os.path.expanduser("~/scripts/youtube_tokens")
DATE_STR     = datetime.datetime.now().strftime("%m%d")
FULL_DATE    = datetime.datetime.now().strftime("%Y%m%d")
VIDEO_DIR    = os.path.expanduser(f"~/Desktop/土豆大王/{FULL_DATE}")
TXT_DIR      = os.path.expanduser(f"~/Outputs/{FULL_DATE}")
PUBLISH_HOUR = 16    # 下午4点发布（北京时间 UTC+8）
CATEGORY_ID  = "19"  # Travel & Events
LM_API_KEY   = os.getenv("LM_API_KEY")
LM_API_URL   = "https://lnapi.com/v1/chat/completions"

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube"]

os.makedirs(TOKENS_DIR, exist_ok=True)

# ── 标题提取（从 video_workflow.py 图片prompt里取的短标题）─────────────
TITLE_MAP = {
    1: "ANDATA E RITORNO IN GIORNATA",
    2: "DA MILANO A ROMA CON SOLI 19 EURO?",
    3: None,  # 动态，从txt提取
    4: None,
    5: None,
}

def extract_title_from_txt(txt_path):
    """从txt文案文件提取短标题（意大利语第一句）"""
    try:
        lines = [l.strip() for l in open(txt_path) if l.strip()
                 and not l.startswith("文案") and l.strip() != "---"]
        if lines:
            first = lines[0]
            # 取第一句（句号/问号/感叹号前）
            m = re.split(r'[.?!,]', first)
            return m[0].strip()[:80]
    except Exception:
        pass
    return f"Viaggio in treno in Italia"

def get_youtube_title(n, txt_path):
    if TITLE_MAP.get(n):
        return TITLE_MAP[n]
    return extract_title_from_txt(txt_path)

# ── AI 生成描述和标签 ─────────────────────────────────────────────────────
def generate_metadata(italian_text, title):
    prompt = f"""你是意大利旅游短视频的 YouTube 运营专家。
根据以下意大利语视频脚本生成 YouTube 发布信息：

标题：{title}
脚本：{italian_text[:500]}

请用JSON格式返回（只返回JSON，不要其他内容）：
{{
  "description": "3-4段意大利语描述，第一段吸引眼球，第二段介绍内容，第三段提到TrainPal和优惠码tr16，第四段引导订阅评论。共200-300字。",
  "tags": ["10-15个标签，中英意混合，包含：Italia, treno, viaggio, TrainPal, 意大利火车, 意大利旅游 等相关词"]
}}"""

    try:
        r = requests.post(LM_API_URL,
            headers={"Authorization": f"Bearer {LM_API_KEY}",
                     "Content-Type": "application/json"},
            json={"model": "gpt-4o-mini",
                  "messages": [{"role": "user", "content": prompt}],
                  "max_tokens": 800},
            timeout=30)
        r.raise_for_status()
        content = r.json()["choices"][0]["message"]["content"]
        # 提取JSON
        m = re.search(r'\{.*\}', content, re.DOTALL)
        if m:
            data = json.loads(m.group())
            return data.get("description", ""), data.get("tags", [])
    except Exception as e:
        print(f"  ⚠ AI生成失败，使用模板: {e}")

    # 模板fallback
    description = (f"{title}\n\n"
                   f"In questo video ti mostro come viaggiare in treno in Italia "
                   f"risparmiando al massimo!\n\n"
                   f"🚂 Scarica TrainPal e inserisci il codice promozionale: TR16\n"
                   f"💰 Ottieni subito l'8% di sconto sul tuo primo biglietto!\n\n"
                   f"👇 Iscriviti al canale per altri consigli sul viaggio in Italia!")
    tags = ["Italia", "treno", "viaggio", "TrainPal", "意大利火车", "意大利旅游",
            "Frecciarossa", "Milano", "Roma", "risparmio", "biglietti treno",
            "travel Italy", "train Italy", "codice sconto"]
    return description, tags

# ── OAuth 授权 ────────────────────────────────────────────────────────────
def get_service(account_idx):
    token_file = f"{TOKENS_DIR}/account_{account_idx}.pkl"
    creds = None

    if os.path.exists(token_file):
        with open(token_file, 'rb') as f:
            creds = pickle.load(f)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(SECRETS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_file, 'wb') as f:
            pickle.dump(creds, f)

    return build('youtube', 'v3', credentials=creds)

# ── 上传视频 ──────────────────────────────────────────────────────────────
def upload_video(account_idx, video_path, title, description, tags, publish_at=None):
    print(f"  上传中: {os.path.basename(video_path)}")
    service = get_service(account_idx)

    status_body = {'selfDeclaredMadeForKids': False}
    if publish_at:
        status_body['privacyStatus'] = 'private'
        status_body['publishAt'] = publish_at
    else:
        status_body['privacyStatus'] = 'public'

    body = {
        'snippet': {
            'title': title[:100],
            'description': description,
            'tags': tags,
            'categoryId': CATEGORY_ID,
            'defaultLanguage': 'it',
        },
        'status': status_body,
    }

    media = MediaFileUpload(video_path, mimetype='video/mp4',
                            resumable=True, chunksize=50*1024*1024)
    request = service.videos().insert(
        part='snippet,status', body=body, media_body=media)

    response = None
    while response is None:
        for attempt in range(5):
            try:
                status, response = request.next_chunk()
                break
            except Exception as e:
                if attempt == 4:
                    raise
                print(f"  ⚠ 重试 {attempt+1}/5: {e}")
                import time; time.sleep(3)
        if status:
            pct = int(status.progress() * 100)
            print(f"  进度: {pct}%", end='\r')

    video_id = response['id']
    if publish_at:
        print(f"  ✅ 上传完成 → https://youtu.be/{video_id}  (定时 {publish_at[:16]})")
    else:
        print(f"  ✅ 上传完成 → https://youtu.be/{video_id}  (立即公开)")
    return video_id

# ── 计算今天下午4点的发布时间（UTC）─────────────────────────────────────
def get_publish_time():
    now = datetime.datetime.now()
    publish = now.replace(hour=PUBLISH_HOUR, minute=0, second=0, microsecond=0)
    # 如果现在已经过了4点，推到明天
    if now >= publish:
        publish += datetime.timedelta(days=1)
    # 北京时间是UTC+8，转成UTC
    publish_utc = publish - datetime.timedelta(hours=8)
    return publish_utc.strftime('%Y-%m-%dT%H:%M:%S.000Z')

# ── 主流程 ────────────────────────────────────────────────────────────────
def setup_account(account_idx):
    print(f"\n=== 授权账号 {account_idx} ===")
    print("浏览器会自动打开，请登录对应的 YouTube 账号并授权...")
    get_service(account_idx)
    print(f"✅ 账号 {account_idx} 授权完成，token已保存")

def run_upload(account_idx=None, now=False):
    if now:
        publish_at = None
        print(f"发布模式: 立即公开")
    else:
        publish_at = get_publish_time()
        print(f"定时发布时间: {publish_at} (UTC) = 北京时间下午4点")

    accounts = [account_idx] if account_idx else [1, 2, 3, 4, 5]

    for n in accounts:
        video_path = f"{VIDEO_DIR}/{DATE_STR}文案{n}_final.mp4"
        txt_path   = f"{TXT_DIR}/{DATE_STR}文案{n}.txt"

        if not os.path.exists(video_path):
            print(f"\n[文案{n}] ⚠ 视频不存在，跳过: {video_path}")
            continue

        print(f"\n=== 文案{n} → 账号{n} ===")

        # 读意大利语文案
        italian_text = ""
        if os.path.exists(txt_path):
            lines = [l.strip() for l in open(txt_path)
                     if l.strip() and not l.startswith("文案") and l.strip() != "---"]
            italian_text = " ".join(lines)

        title = get_youtube_title(n, txt_path)
        print(f"  标题: {title}")

        print(f"  生成描述和标签...")
        description, tags = generate_metadata(italian_text, title)

        try:
            upload_video(n, video_path, title, description, tags, publish_at)
        except Exception as e:
            print(f"  ❌ 上传失败: {e}")

    print(f"\n{'='*50}")
    if now:
        print(f"✅ 全部完成，视频已立即公开发布")
    else:
        print(f"✅ 全部完成，视频将在北京时间下午4点自动发布")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--setup', type=int, metavar='N', help='首次授权第N个账号')
    parser.add_argument('--account', type=int, metavar='N', help='只上传第N个账号')
    parser.add_argument('--now', action='store_true', help='立即公开发布（不定时）')
    args = parser.parse_args()

    if args.setup:
        setup_account(args.setup)
    else:
        run_upload(args.account, now=args.now)

if __name__ == "__main__":
    main()
