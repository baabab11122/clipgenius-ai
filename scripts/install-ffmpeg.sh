#!/usr/bin/env bash
# Installeer een statische FFmpeg in .tools/ als ffmpeg niet in je PATH staat.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS="$ROOT/.tools"
mkdir -p "$TOOLS"

if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
  echo "FFmpeg staat al in je PATH: $(command -v ffmpeg)"
  exit 0
fi

echo "Statische FFmpeg downloaden naar $TOOLS …"
curl -fsSL -o "$TOOLS/ffmpeg.tar.xz" \
  https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz
tar -xJf "$TOOLS/ffmpeg.tar.xz" -C "$TOOLS"
rm -f "$TOOLS/ffmpeg.tar.xz"

EXTRACTED="$(find "$TOOLS" -maxdepth 1 -type d -name 'ffmpeg-*-static' | head -n 1)"
if [ -z "$EXTRACTED" ]; then
  echo "Kon de FFmpeg-map niet vinden." >&2
  exit 1
fi

ln -sf "$EXTRACTED/ffmpeg" "$TOOLS/ffmpeg"
ln -sf "$EXTRACTED/ffprobe" "$TOOLS/ffprobe"

echo "Klaar. Zet dit in .env:"
echo "FFMPEG_BIN=$TOOLS/ffmpeg"
echo "FFPROBE_BIN=$TOOLS/ffprobe"
