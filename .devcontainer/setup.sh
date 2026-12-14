#!/usr/bin/env bash
# Eenmalige voorbereiding in GitHub Codespaces: FFmpeg, Python-pakketten en de studio.
set -e

cd "$(dirname "$0")/.."

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "FFmpeg installeren…"
  sudo apt-get update -qq
  sudo apt-get install -y -qq ffmpeg fonts-dejavu-core
fi

echo "Python-pakketten installeren…"
python3 -m pip install -q --upgrade pip
python3 -m pip install -q -r backend/requirements.txt

echo "Studio-pakketten installeren…"
cd frontend
npm ci --no-audit --no-fund
cd ..

if [ ! -f .env ] && [ -f .env.example ]; then
  cp .env.example .env
fi

echo "Klaar."
