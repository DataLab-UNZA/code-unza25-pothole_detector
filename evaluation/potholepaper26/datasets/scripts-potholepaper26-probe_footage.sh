#!/bin/bash
# usage: probe.sh <file>  -> one JSON line
f="$1"; id=$(echo "$f" | md5sum | cut -c1-10)
meta=$(ffprobe -v error -show_entries format=duration,size:format_tags=creation_time:stream=codec_type,codec_name,width,height,r_frame_rate -of json "$f" 2>/dev/null | tr -d '\n')
txt=""
for t in 2; do
  ffmpeg -v error -ss $t -i "$f" -frames:v 1 -vf "crop=iw:ih*0.06:0:ih*0.94,format=gray,scale=iw*1.5:-1" -y /tmp/s_$id.png 2>/dev/null
  txt=$(tesseract /tmp/s_$id.png - --psm 6 2>/dev/null | tr '\n' ' ')
done
rm -f /tmp/s_$id.png
python3 -c 'import json,sys; print(json.dumps({"file":sys.argv[1],"meta":json.loads(sys.argv[2] or "{}"),"ocr":sys.argv[3]}))' "$f" "$meta" "$txt"
