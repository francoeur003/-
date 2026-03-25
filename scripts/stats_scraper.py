#!/usr/bin/env python3
"""
stats_scraper.py - 每日自动抓取5个账号在TikTok/Instagram/YouTube的数据
结果追加到 ~/scripts/stats_history.csv
"""

import subprocess, json, csv, os, datetime

TODAY = datetime.datetime.now().strftime("%Y-%m-%d")
OUTPUT = os.path.expanduser("~/scripts/stats_history.csv")

ACCOUNTS = [
    {
        "name": "账号1",
        "tiktok":   "https://www.tiktok.com/@estrellaaa370",
        "instagram": "https://www.instagram.com/teyalochisuel",
        "youtube":   "https://www.youtube.com/@monicamapa",
    },
    {
        "name": "账号2",
        "tiktok":   "https://www.tiktok.com/@sueoslbricos",
        "instagram": "https://www.instagram.com/sunenoslbericos",
        "youtube":   "https://www.youtube.com/@ariane-p6i",
    },
    {
        "name": "账号3",
        "tiktok":   None,
        "instagram": "https://www.instagram.com/edwardbthiboylbelvagr",
        "youtube":   "https://www.youtube.com/@judehills-y5j",
    },
    {
        "name": "账号4",
        "tiktok":   "https://www.tiktok.com/@elisa.moretti30",
        "instagram": "https://www.instagram.com/elisamorettizz",
        "youtube":   "https://www.youtube.com/@edwardoturcotte",
    },
    {
        "name": "账号5",
        "tiktok":   None,
        "instagram": "https://www.instagram.com/valentinarizzi6",
        "youtube":   "https://www.youtube.com/@mauriceoberbrunner",
    },
]

def yt_dlp_stats(url):
    """用 yt-dlp 抓取频道/账号统计"""
    if not url:
        return {}
    try:
        cmd = [
            "yt-dlp", "--skip-download", "--dump-single-json",
            "--flat-playlist", "--playlist-items", "0",
            "--no-warnings", url
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            return {"error": result.stderr.strip()[:100]}
        data = json.loads(result.stdout)
        return {
            "followers":    data.get("channel_follower_count") or data.get("uploader_follower_count"),
            "videos":       data.get("playlist_count"),
            "views":        data.get("view_count"),
            "channel_name": data.get("channel") or data.get("uploader"),
        }
    except Exception as e:
        return {"error": str(e)[:100]}

def main():
    rows = []
    for acc in ACCOUNTS:
        print(f"\n=== {acc['name']} ===")
        row = {"date": TODAY, "account": acc["name"]}

        for platform in ["tiktok", "instagram", "youtube"]:
            url = acc.get(platform)
            if url:
                print(f"  {platform}...", end=" ", flush=True)
                stats = yt_dlp_stats(url)
                print(stats)
                row[f"{platform}_followers"] = stats.get("followers", "")
                row[f"{platform}_views"]     = stats.get("views", "")
                row[f"{platform}_videos"]    = stats.get("videos", "")
                row[f"{platform}_error"]     = stats.get("error", "")
            else:
                row[f"{platform}_followers"] = ""
                row[f"{platform}_views"]     = ""
                row[f"{platform}_videos"]    = ""
                row[f"{platform}_error"]     = "N/A"

        rows.append(row)

    # 写入CSV
    fieldnames = ["date", "account",
                  "tiktok_followers", "tiktok_views", "tiktok_videos", "tiktok_error",
                  "instagram_followers", "instagram_views", "instagram_videos", "instagram_error",
                  "youtube_followers", "youtube_views", "youtube_videos", "youtube_error"]

    file_exists = os.path.exists(OUTPUT)
    with open(OUTPUT, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerows(rows)

    print(f"\n✅ 数据已保存到 {OUTPUT}")

if __name__ == "__main__":
    main()
