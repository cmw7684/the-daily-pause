#!/usr/bin/env bash
# Mix a voice-only Weeks Pause episode with one continuous ambient bed.
# Runs inside the HeyGen sandbox (needs curl, ffmpeg, ffprobe, python3).
# Usage: bash mix.sh "<voice-only episode mp4 url>" <bed name, e.g. 3-soft-rain> [next bed name]
# Output: ~/episode.mp4 (voice + music, then 30 s of music only with a gentle 10 s fade-out)
set -euo pipefail
VOICE_URL="$1"; BED="$2"; NEXT="${3:-1-dawn-pads}"
RAW=https://raw.githubusercontent.com/cmw7684/the-daily-pause/main
cd ~
rm -f voice.mp4 bed1.mp3 bed2.mp3 scene.png episode.mp4
curl -fsS -o voice.mp4 "$VOICE_URL"
curl -fsS -o bed1.mp3 "$RAW/music/$BED.mp3"
curl -fsS -o bed2.mp3 "$RAW/music/$NEXT.mp3"
curl -fsS -o scene.png "$RAW/scene.png"
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 voice.mp4)
T=$(python3 -c "print(round($D + 30, 2))")
FO=$(python3 -c "print(round($T - 10, 2))")
echo "voice ${D}s, episode ${T}s"
# bed1 then bed2 with a long crossfade, so even a very long episode never repeats or cuts
ffmpeg -loglevel error -y -loop 1 -framerate 5 -i scene.png -i voice.mp4 -i bed1.mp3 -i bed2.mp3 \
  -filter_complex "[2:a][3:a]acrossfade=d=8[bed];[bed]atrim=0:$T,asetpts=N/SR/TB,volume=0.18,afade=t=in:d=4,afade=t=out:st=$FO:d=10[m];[1:a]apad=whole_dur=$T[v];[v][m]amix=inputs=2:normalize=0:duration=first[a]" \
  -map 0:v -map "[a]" -t "$T" -c:v libx264 -preset veryfast -tune stillimage -pix_fmt yuv420p \
  -c:a aac -b:a 160k -ar 44100 -movflags +faststart episode.mp4
OUT=$(ffprobe -v error -show_entries format=duration -of csv=p=0 episode.mp4)
SIZE=$(stat -c %s episode.mp4)
echo "episode.mp4 duration ${OUT}s size_bytes ${SIZE}"
