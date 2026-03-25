#!/bin/bash
# assemble_today.sh - 批量拼接当日文案视频
# 用法:
#   bash assemble_today.sh           # 拼接所有文案，无BGM
#   bash assemble_today.sh 3         # 只拼文案3
#   bash assemble_today.sh all bgm=<路径>  # 指定BGM

DATE=$(date +%Y%m%d)
MMDD=$(date +%m%d)
AUDIO_DIR="$HOME/Desktop/土豆大王/$DATE"
SCRIPT_DIR="$HOME/Outputs/$DATE"
BGM="none"

# 解析参数
TARGETS="1 2 3 4 5"
for arg in "$@"; do
  if [[ $arg == bgm=* ]]; then
    BGM="${arg#bgm=}"
  elif [[ $arg =~ ^[1-5]$ ]]; then
    TARGETS="$arg"
  fi
done

echo "日期: $DATE  BGM: $BGM"
echo "处理文案: $TARGETS"
echo "============================================"

for n in $TARGETS; do
  mp3="$AUDIO_DIR/${MMDD}文案${n}.mp3"
  txt="$SCRIPT_DIR/${MMDD}文案${n}.txt"
  jpg="$AUDIO_DIR/${MMDD}文案${n}.jpg"
  out="$AUDIO_DIR/${MMDD}文案${n}_final.mp4"

  if [ ! -f "$mp3" ] || [ ! -f "$txt" ] || [ ! -f "$jpg" ]; then
    echo "⚠️  文案${n} 文件不全，跳过"
    continue
  fi

  echo ""
  echo "===== 文案${n} ====="
  python3 "$HOME/scripts/assemble_video.py" "$mp3" "$txt" "$jpg" "$out" "$BGM"
done

echo ""
echo "============================================"
echo "全部完成 → $AUDIO_DIR"
